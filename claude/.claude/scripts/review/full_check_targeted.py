"""Targeted changed-path check runner for review/full_check.py."""

import os
import pathlib
import shlex
import shutil
import stat
import sys
import tempfile
import time
from typing import NamedTuple

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent / folder) for folder in (".", "../lib", "../code")]

import base_failure_run
import bash_ast
import check_output
import check_scope
import expected_red
import format_files
import full_check_receipt
import gate_env
import github_run
import launched_command
import pre_commit_format
import script_utils
import suites_on_github
import worktree_snapshot
from full_check_base import (
    CHECK_COMMAND_ERROR_PREFIX,
    CHECK_ONLY_PASSED,
    NOT_RUN_TIMEOUT,
    PASSED,
    full_suite_runs_in_ci,
    is_environment_gap_result,
    is_setup_fault_result,
)


def targeted_phase_steps(repo, commands, plan, phase):
    if not plan:
        return commands, []
    lines = (repo / plan).read_text().splitlines()
    kept, left_out = [], []
    for command in commands:
        step, excluded = expected_red.check_for_phase(command, lines, phase)
        if step:
            kept.append(step)
        left_out.extend(entry for entry in excluded if entry not in left_out)
    return kept, left_out


def targeted_exit(result):
    if result in (PASSED, CHECK_ONLY_PASSED):
        return 0
    if (
        is_setup_fault_result(result)
        or is_environment_gap_result(result)
        or result.startswith(CHECK_COMMAND_ERROR_PREFIX)
    ):
        return 2
    return 1


def targeted_setup_failed(check):
    if check["exit_code"] != 2:
        return False
    parsed = bash_ast.read_command(check["cmd"])
    if not parsed.readable:
        return False
    return any(
        pathlib.Path(word).name == "full_check.py" and "--targeted" in words
        for statement in parsed.statements
        for words in (launched_command.command_after_wrappers(list(statement.all_words)),)
        for word in words[:2]
    )


def local_targeted_commands(repo, commands, source):
    setting = suites_on_github.read_setting(source)
    workflow = repo / github_run.WORKFLOW_DIR / github_run.workflow_for(repo)
    in_ci = full_suite_runs_in_ci(repo)
    kept = []
    for command in commands:
        if suites_on_github.skips_check(setting, in_ci, command, repo, workflow.is_file()):
            print(f"targeted check: deferred to CI: {command}")
        else:
            kept.append(command)
    return kept


class BaseJudgment(NamedTuple):
    excused: bool
    base_failure: dict | None
    entry: dict | None
    note: str


def judge_against_base(repo, command, step_output, base, timeout, env, run_fn):
    """None when the failing step cannot be compared with the base (not a command whose only step is a unittest-format
    step, since the other steps' results are not compared, or a report that does not split into blocks). Else
    whether every failing block also fails the same way on the base commit. A store that cannot be read raises
    ValueError or OSError."""
    if not check_scope.runs_only_unittest_format_step(command):
        return None

    head_blocks = check_output.failure_blocks(repo, step_output, base_failure_run.env_dirs(repo, command))
    if not head_blocks:
        return None

    found = base_failure_run.base_blocks(repo, base, command, env, timeout, run_fn)
    if found.row is None:
        return BaseJudgment(False, None, None, f"targeted check: no base run was made: {found.reason}")

    row = found.row
    if row["blocks"] is None:
        why = "timed out" if row["timed_out"] else "had no failure blocks to compare"
        return BaseJudgment(False, None, None, f"targeted check: the base run of this command {why}")

    unmatched = sorted(key for key, value in head_blocks.items() if row["blocks"].get(key) != value)
    if unmatched:
        note = "targeted check: not failing the same way on the base commit: " + "; ".join(unmatched)
        return BaseJudgment(False, None, None, note)

    base_failure = {"commit": base, "run_id": row["run_id"]}
    entry = {"command": command, "base": base, "base_run": row["run_id"], "tests": sorted(head_blocks)}
    return BaseJudgment(True, base_failure, entry, "")


def _snapshot_entry(target):
    if target.is_symlink():
        return True, os.readlink(target), None
    if target.is_file():
        return False, target.read_bytes(), stat.S_IMODE(target.lstat().st_mode)
    return None


def _snapshot_files(repo, rel_paths, before):
    paths = set(rel_paths) | set((before or {}).get("codes", ()))
    saved = {}
    for rel in sorted(paths):
        entry = _snapshot_entry(repo / rel)
        if entry is not None:
            saved[rel] = entry
    return saved


def _remove_path(target):
    if target.is_symlink() or target.is_file():
        target.unlink()
    elif target.is_dir():
        shutil.rmtree(target)


def _restore_one_entry(repo, rel, entry):
    is_link, old_payload, old_mode = entry
    target = repo / rel
    if is_link:
        if target.is_symlink() and os.readlink(target) == old_payload:
            return False
        target.parent.mkdir(parents=True, exist_ok=True)
        _remove_path(target)
        os.symlink(old_payload, target)
        return True
    current_mode = stat.S_IMODE(target.lstat().st_mode) if target.is_file() and not target.is_symlink() else None
    bytes_differ = current_mode is None or target.read_bytes() != old_payload
    if not bytes_differ and current_mode == old_mode:
        return False
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.is_symlink() or target.is_dir():
        _remove_path(target)
    if bytes_differ:
        script_utils.write_text_atomically(target, old_payload)
    os.chmod(target, old_mode)
    return True


def _restore_modified_files(repo, saved, before):
    modified = [rel for rel, entry in saved.items() if _restore_one_entry(repo, rel, entry)]
    changed, _rewrote, _created = worktree_snapshot.changes_since(before)
    extra = [path for path in changed if path not in saved]
    if extra:
        script_utils.run_or_raise(
            ["git", "--literal-pathspecs", "checkout", "--", *extra], script_utils.GitCallError, cwd=repo, check=True
        )
        modified.extend(extra)
    return sorted(dict.fromkeys(modified))


def _tree_changed(repo, log, tree, head):
    return (
        not tree
        or not head
        or full_check_receipt.current_tree(repo, log) != tree
        or full_check_receipt.current_head(repo) != head
    )


def _run_pre_commit_step(
    repo,
    pre_commit_cmd,
    changed_paths,
    deadline,
    env,
    base,
    left_out,
    scratch_path,
    output,
    *,
    run_fn,
    print_result_fn,
    empty_details_fn,
):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        print_result_fn(NOT_RUN_TIMEOUT, empty_details_fn(), left_out, command=pre_commit_cmd, label="targeted check")
        return 1
    before = worktree_snapshot.take(repo)
    saved = _snapshot_files(repo, changed_paths, before)
    modified = []
    try:
        result, tail, details = run_fn(
            repo, pre_commit_cmd, scratch_path, remaining, env=env, base=base, targeted=True, check_only=True
        )
    finally:
        modified = _restore_modified_files(repo, saved, before)
    output.write(f"$ {pre_commit_cmd}\n".encode())
    with open(scratch_path, "rb") as step_log:
        shutil.copyfileobj(step_log, output)
    output.write(b"\n")
    if modified:
        restored = set(modified)
        for kind in ("changed", "rewrote_edited"):
            details[kind] = [path for path in details.get(kind, ()) if path not in restored]
    status = targeted_exit(result)
    if modified and status == 0:
        result = "failed (pre-commit hooks modified files)"
        status = 1
    print_result_fn(result, details, left_out, command=pre_commit_cmd, label="targeted check")
    if modified:
        print("targeted check: pre-commit hooks modified files (restored for check): " + ", ".join(modified))
    if status:
        print(tail)
    return status


def _run_pre_commit_fallback(repo, changed_paths, deadline, left_out, output, *, print_result_fn, empty_details_fn):
    if deadline - time.monotonic() <= 0:
        print_result_fn(
            NOT_RUN_TIMEOUT, empty_details_fn(), left_out, command="pre-commit fallback", label="targeted check"
        )
        return 1
    problems = format_files.pre_commit_fallback_problems(str(repo), changed_paths)
    if not problems:
        print_result_fn(
            CHECK_ONLY_PASSED, empty_details_fn(), left_out, command="pre-commit fallback", label="targeted check"
        )
        return 0
    for command, problem_output in problems:
        output.write(f"$ {command}\n{problem_output}\n\n".encode())
    print_result_fn("failed (exit 1)", empty_details_fn(), left_out, command=problems[0][0], label="targeted check")
    for command, problem_output in problems:
        print(f"$ {command}\n{problem_output}")
    return 1


def _run_pre_commit_check(
    repo,
    log,
    tree,
    head,
    pre_commit_cmd,
    pre_commit_fallback,
    changed_paths,
    deadline,
    env,
    base,
    left_out,
    scratch_path,
    output,
    *,
    run_fn,
    print_result_fn,
    empty_details_fn,
):
    if pre_commit_cmd:
        status = _run_pre_commit_step(
            repo,
            pre_commit_cmd,
            changed_paths,
            deadline,
            env,
            base,
            left_out,
            scratch_path,
            output,
            run_fn=run_fn,
            print_result_fn=print_result_fn,
            empty_details_fn=empty_details_fn,
        )
        if status:
            return status
        if _tree_changed(repo, log, tree, head):
            print("targeted check: the command changed the checked tree")
            return 1
        return 0
    if pre_commit_fallback:
        return _run_pre_commit_fallback(
            repo,
            changed_paths,
            deadline,
            left_out,
            output,
            print_result_fn=print_result_fn,
            empty_details_fn=empty_details_fn,
        )
    return 0


def run_targeted_steps(
    repo,
    commands,
    args,
    base,
    env,
    left_out,
    run_id,
    *,
    run_fn,
    print_result_fn,
    empty_details_fn,
    pre_commit_cmd=None,
    pre_commit_fallback=False,
    changed_paths=(),
):
    """Judge each command separately under one deadline and keep a single combined log. A failing unittest-format step
    whose every failure block also fails the same way on the base commit is excused and recorded on the evidence."""
    deadline = time.monotonic() + args.timeout
    log = pathlib.Path(args.log).resolve()
    log.parent.mkdir(parents=True, exist_ok=True)
    tested = False
    base_failures = []
    tree = full_check_receipt.current_tree(repo, log)
    head = full_check_receipt.current_head(repo)
    git_dir = script_utils.git_path(repo, ".")
    with tempfile.NamedTemporaryFile(dir=git_dir) as scratch, log.open("wb") as output:
        for command in commands:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                print_result_fn(NOT_RUN_TIMEOUT, empty_details_fn(), left_out, command=command, label="targeted check")
                return 1
            result, tail, details = run_fn(repo, command, scratch.name, remaining, env=env, base=base, targeted=True)
            output.write(f"$ {command}\n".encode())
            with open(scratch.name, "rb") as step_log:
                shutil.copyfileobj(step_log, output)
            output.write(b"\n")
            status = targeted_exit(result)
            judgment = None
            if status == 1:
                step_output = pathlib.Path(scratch.name).read_text(errors="replace")
                try:
                    judgment = judge_against_base(repo, command, step_output, base, args.timeout, env, run_fn)
                except (ValueError, OSError) as error:
                    print_result_fn(result, details, left_out, command=command, label="targeted check")
                    print(f"targeted check: base evidence unreadable: {error}")
                    return 2
            if judgment and judgment.excused:
                details["base_failure"] = judgment.base_failure
                base_failures.append(judgment.entry)
            print_result_fn(result, details, left_out, command=command, label="targeted check")
            if status and not (judgment and judgment.excused):
                if judgment:
                    print(judgment.note)
                print(tail)
                return status
            tested |= result == PASSED and check_scope.runs_tests(command)
            if _tree_changed(repo, log, tree, head):
                print("targeted check: the command changed the checked tree")
                return 1
        pre_commit_status = _run_pre_commit_check(
            repo,
            log,
            tree,
            head,
            pre_commit_cmd,
            pre_commit_fallback,
            changed_paths,
            deadline,
            env,
            base,
            left_out,
            scratch.name,
            output,
            run_fn=run_fn,
            print_result_fn=print_result_fn,
            empty_details_fn=empty_details_fn,
        )
        if pre_commit_status:
            return pre_commit_status
    full_check_receipt.write_targeted_evidence(
        repo, run_id, log, tree, base, args.plan, args.phase, tested, base_failures=base_failures
    )
    return 0


def _pre_commit_plan(repo, base, env):
    changed = script_utils.changed_files(repo, base, with_deleted=True)
    changed_paths = [path for path in changed if (repo / path).is_file()]
    if not changed_paths or not (repo / pre_commit_format.PRE_COMMIT_CONFIG).is_file():
        return None, False, changed_paths
    runner = pre_commit_format.pre_commit_runner(repo, env)
    if runner:
        return shlex.join([*runner, "run", "--files", *changed_paths]), False, changed_paths
    return None, True, changed_paths


def run_targeted(args, parser, source, *, run_fn, print_result_fn, empty_details_fn):
    """Run only commands derived for changed paths and never write a full-check receipt."""
    import gate_commands

    repo = pathlib.Path(args.repo).resolve()
    base = script_utils.git_output(repo, "rev-parse", "--verify", "--end-of-options", f"{args.base}^{{commit}}")
    if not base:
        parser.error("--targeted requires --base to name a commit")
    run_id = full_check_receipt.start_targeted_evidence(repo, base, args.plan, args.phase)
    try:
        env = gate_env.repo_check_env(repo, args.plan)
        commands = gate_commands.changed_gate_commands(repo, base, args.plan or gate_commands.NO_PLAN, args.phase, env)
        commands, left_out = targeted_phase_steps(repo, commands, args.plan, args.phase)
        commands = local_targeted_commands(repo, commands, source)
        pre_commit_cmd, pre_commit_fallback, changed_paths = _pre_commit_plan(repo, base, env)
    except (OSError, ValueError) as error:
        parser.error(f"targeted check configuration ({args.plan or repo}): {error}")
    if not commands and not pre_commit_cmd and not pre_commit_fallback:
        print("targeted check: not run (no changed-path test or lint command resolved)")
        for entry in left_out:
            print("expected red: " + expected_red.entry_text(entry))
        tree = full_check_receipt.current_tree(repo, args.log)
        full_check_receipt.write_targeted_evidence(repo, run_id, args.log, tree, base, args.plan, args.phase, False)
        return 0
    for command in commands:
        parsed = bash_ast.read_command(command)
        if not parsed.readable or any(statement.operator not in {"", "&&"} for statement in parsed.statements):
            parser.error(f"targeted check steps must propagate failure with &&: {command}")
        step_words = [launched_command.command_after_wrappers(list(s.all_words)) for s in parsed.statements]
        if sum(check_scope.step_runs_tests(words) for words in step_words) > 1:
            parser.error(f"list each targeted test command separately: {command}")
    return run_targeted_steps(
        repo,
        commands,
        args,
        base,
        env,
        left_out,
        run_id,
        run_fn=run_fn,
        print_result_fn=print_result_fn,
        empty_details_fn=empty_details_fn,
        pre_commit_cmd=pre_commit_cmd,
        pre_commit_fallback=pre_commit_fallback,
        changed_paths=changed_paths,
    )
