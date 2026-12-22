"""Targeted changed-path check runner for review/full_check.py."""

import datetime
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
import coder_gate_commands
import command_runs
import expected_red
import format_files
import full_check_receipt
import gate_env
import github_run
import launched_command
import pre_commit_format
import script_utils
import step_changes
import suites_on_github
import worktree_snapshot
from full_check_base import (
    CHECK_COMMAND_ERROR_PREFIX,
    CHECK_ONLY_PASSED,
    NOT_RUN_TIMEOUT,
    PASSED,
    empty_details,
    full_suite_runs_in_ci,
    is_environment_gap_result,
    is_setup_fault_result,
    print_result,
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
    deferred = []
    for command in commands:
        if suites_on_github.skips_check(setting, in_ci, command, repo, workflow.is_file()):
            print(f"targeted check: deferred to CI: {command}")
            deferred.append(command)
        else:
            kept.append(command)
    return kept, deferred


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


class ArtifactJudgment(NamedTuple):
    excused: bool
    entry: dict | None
    note: str


def _judge_changes(repo, command, changes, base, timeout, env, run_fn):
    """Whether the same command on the base commit leaves every changed file the same way (deleted, or with the same
    content) and also creates every created one. A store that cannot be read raises ValueError or OSError."""
    found = base_failure_run.base_blocks(repo, base, command, env, timeout, run_fn)
    if found.row is None:
        return ArtifactJudgment(False, None, f"targeted check: no base run was made: {found.reason}")

    row = found.row
    if row["changed"] is None or row["created"] is None:
        return ArtifactJudgment(False, None, "targeted check: the base run of this command timed out")

    on_base = row["changed"]
    changed = sorted(
        path
        for path, digest in changes.changed.items()
        if digest == worktree_snapshot.UNREADABLE or path not in on_base or on_base[path] != digest
    )
    created = sorted(set(changes.created) - set(row["created"]))
    notes = []
    if changed:
        notes.append("targeted check: not changed the same way on the base commit: " + "; ".join(changed))
    if created:
        notes.append("targeted check: not created the same way on the base commit: " + "; ".join(created))
    if notes:
        return ArtifactJudgment(False, None, "\n".join(notes))

    entry = {"command": command, "base": base, "base_run": row["run_id"], "paths": changes.paths}
    return ArtifactJudgment(True, entry, "")


def _tree_change_status(context, step, changes, dirty_files):
    """None when the step left the checked tree as it was, or changed only files the same command also changes on the
    base commit: those are put back and their entry appended to `context.base_artifacts`. Else the exit status: 2 when
    the base evidence cannot be read, 1 when the tree stays changed."""
    repo, log, tree, head = context.repo, context.log, context.tree, context.head
    if not _tree_changed(repo, log, tree, head):
        return None

    artifact = None
    if not step.check_only and changes.paths and full_check_receipt.current_head(repo) == head:
        try:
            artifact = _judge_changes(
                repo, step.command, changes, context.base, context.timeout, context.env, context.run_fn
            )
        except (ValueError, OSError) as error:
            print(f"targeted check: base evidence unreadable: {error}")
            return 2

    if artifact and artifact.excused:
        try:
            problem = step_changes.put_back(repo, changes, dirty_files)
        except (OSError, script_utils.GitCallError) as error:
            problem = f"could not put files back: {error}"
        if problem:
            print(f"targeted check: {problem}")
        else:
            _report_put_back(changes)
            context.base_artifacts.append(artifact.entry)
    elif artifact:
        print(artifact.note)

    if _tree_changed(repo, log, tree, head):
        print("targeted check: the command changed the checked tree")
        return 1
    return None


def _report_put_back(changes):
    if changes.changed:
        print("targeted check: put back files the base run also changes: " + ", ".join(sorted(changes.changed)))
    if changes.created:
        print("targeted check: removed files the base run also creates: " + ", ".join(sorted(changes.created)))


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
    worktree_snapshot.restore_from_index(repo, extra)
    modified.extend(extra)
    return sorted(dict.fromkeys(modified))


def _tree_changed(repo, log, tree, head):
    return (
        not tree
        or not head
        or full_check_receipt.current_tree(repo, log) != tree
        or full_check_receipt.current_head(repo) != head
    )


class TargetedStep(NamedTuple):
    """Only the final hook step has files to restore. A missing hook runner selects the fallback."""

    command: str | None
    hook_paths: list[str] | None = None

    @property
    def check_only(self):
        return self.hook_paths is not None


def _run_step(repo, step, scratch_path, remaining, env, base, run_fn):
    before = worktree_snapshot.take(repo) if step.check_only else None
    saved = _snapshot_files(repo, step.hook_paths, before) if step.check_only else None
    modified = []
    try:
        result, tail, details = run_fn(
            repo, step.command, scratch_path, remaining, env=env, base=base, targeted=True, check_only=step.check_only
        )
    finally:
        if saved is not None:
            modified = _restore_modified_files(repo, saved, before)
    if modified:
        restored = set(modified)
        for kind in ("changed", "rewrote_edited"):
            details[kind] = [path for path in details.get(kind, ()) if path not in restored]
        if targeted_exit(result) == 0:
            result = "failed (pre-commit hooks modified files)"
    return result, tail, details, modified


class StepContext(NamedTuple):
    """What every step of one targeted check shares."""

    repo: pathlib.Path
    log: pathlib.Path
    scratch_path: str
    env: dict
    base: str
    plan: str | None
    run_fn: object
    timeout: float
    tree: str | None
    head: str | None
    left_out: list
    output: object
    backup_folder: pathlib.Path
    reused: list
    base_failures: list
    base_artifacts: list


class StepOutcome(NamedTuple):
    status: int | None
    result: str


def _append_step_log(context, command):
    context.output.write(f"$ {command}\n".encode())
    with open(context.scratch_path, "rb") as step_log:
        shutil.copyfileobj(step_log, context.output)
    context.output.write(b"\n")


def _reuse_step(context, step, state, remaining):
    """The StepOutcome of the recorded run of the same command on the same tree and environment, added to
    `context.reused`, or None when the command must run. A recorded run counts only as a fresh one would: its failures
    and its file changes must be those of the base commit. A store that cannot be read raises ValueError or OSError."""
    found = command_runs.find_reusable_run(state)
    if found.env_differs:
        print("targeted check: ran again, environment differs: " + ", ".join(found.env_differs))
    if not found.run:
        return None

    repo, env, base = context.repo, context.env, context.base
    result, _tail, details = context.run_fn(
        repo, step.command, context.scratch_path, remaining, env=env, base=base, targeted=True, recorded=found.run
    )
    status = targeted_exit(result)
    judgment = None
    if status == 1:
        judgment = judge_against_base(repo, step.command, found.run.output, base, context.timeout, env, context.run_fn)
    excused = bool(judgment and judgment.excused)
    if status and not excused:
        return None

    row = found.run.row
    if row["changed"] or row["created"]:
        changes = step_changes.StepChanges(row["changed"], dict.fromkeys(row["created"]))
        artifact = _judge_changes(repo, step.command, changes, base, context.timeout, env, context.run_fn)
        if not artifact.excused:
            return None
        context.base_artifacts.append(artifact.entry)

    context.reused.append(_reuse_entry(step.command, row))
    if excused:
        details["base_failure"] = judgment.base_failure
        context.base_failures.append(judgment.entry)
    _append_step_log(context, step.command)
    _report_step(result, details, context.left_out, step.command, [], judgment)
    return StepOutcome(None, result)


def _judge_step(context, step, result, tail, details, modified, changes, dirty_files):
    """The exit status that ends the check after a fresh run of `step`, or None to go on."""
    repo, command, left_out = context.repo, step.command, context.left_out
    status = targeted_exit(result)
    judgment = None
    if status == 1 and not step.check_only:
        step_output = pathlib.Path(context.scratch_path).read_text(errors="replace")
        try:
            judgment = judge_against_base(
                repo, command, step_output, context.base, context.timeout, context.env, context.run_fn
            )
        except (ValueError, OSError) as error:
            print_result(result, details, left_out, command=command, label="targeted check")
            print(f"targeted check: base evidence unreadable: {error}")
            return 2
    excused = bool(judgment and judgment.excused)
    if excused:
        details["base_failure"] = judgment.base_failure
        context.base_failures.append(judgment.entry)
    _report_step(result, details, left_out, command, modified, judgment)
    if status and not excused:
        print(tail)
        return status
    return _tree_change_status(context, step, changes, dirty_files)


def _run_fresh_step(context, step, state, backup_dir, remaining):
    """Run `step`, judge it and record it for a later check. The pre-commit step restores its own files and is not
    recorded."""
    repo = context.repo
    dirty_files = None if step.check_only else step_changes.save_dirty_files(repo, context.log, backup_dir)
    result, tail, details, modified = _run_step(
        repo, step, context.scratch_path, remaining, context.env, context.base, context.run_fn
    )
    changes = step_changes.left_by_step(repo, details)
    _append_step_log(context, step.command)

    finished = None
    if not step.check_only and result != NOT_RUN_TIMEOUT:
        output = pathlib.Path(context.scratch_path).read_text(errors="replace")
        finished = command_runs.finished_run(repo, details.get("exit_code"), output, changes.changed, changes.created)
    status = _judge_step(context, step, result, tail, details, modified, changes, dirty_files)
    # Recorded after the put-back: a row is written only for a tree that is as it was before the run.
    if finished:
        command_runs.record_finished_run(command_runs.TARGETED_CHECK, state, finished)
    if dirty_files:
        step_changes.settle_backup(dirty_files)
    return StepOutcome(status, result)


def _check_step(context, step, backup_dir, remaining):
    """Reuse or run one command step. The pre-commit step always runs."""
    if step.check_only:
        return _run_fresh_step(context, step, None, backup_dir, remaining)

    state = command_runs.state_before(context.repo, step.command, context.env, context.plan, context.log)
    try:
        reused = _reuse_step(context, step, state, remaining)
    except (ValueError, OSError) as error:
        print(f"targeted check: base evidence unreadable: {error}")
        return StepOutcome(2, "")
    if reused:
        # A file edited while the base run went still voids the check.
        no_changes = step_changes.StepChanges({}, {})
        status = _tree_change_status(context, step, no_changes, None)
        return StepOutcome(status, reused.result)
    return _run_fresh_step(context, step, state, backup_dir, remaining)


def _reuse_entry(command, row):
    """Print that `row` stood in for a run of `command`, and return its evidence entry."""
    ran_at = datetime.datetime.fromtimestamp(row["at"], datetime.timezone.utc).isoformat(timespec="seconds")
    print(f"targeted check: reused the {row['source']} run of {ran_at}: {command}")
    return {"command": command, "run_id": row["run_id"], "source": row["source"], "at": row["at"]}


def _report_step(result, details, left_out, command, modified, judgment):
    print_result(result, details, left_out, command=command, label="targeted check")
    if modified:
        print("targeted check: pre-commit hooks modified files (restored for check): " + ", ".join(modified))
    if judgment and not judgment.excused:
        print(judgment.note)


def _run_pre_commit_fallback(repo, changed_paths, left_out, output):
    problems = format_files.pre_commit_fallback_problems(str(repo), changed_paths)
    if not problems:
        print_result(
            CHECK_ONLY_PASSED, empty_details(), left_out, command="pre-commit fallback", label="targeted check"
        )
        return 0
    for command, problem_output in problems:
        output.write(f"$ {command}\n{problem_output}\n\n".encode())
    print_result("failed (exit 1)", empty_details(), left_out, command=problems[0][0], label="targeted check")
    for command, problem_output in problems:
        print(f"$ {command}\n{problem_output}")
    return 1


def run_targeted_steps(repo, steps, args, base, env, left_out, run_id, *, run_fn, deferred_to_ci=False):
    """Check the deadline before each step and give executable steps the remaining time. Base comparisons and
    fallback lint use separate timeouts. Keep one log and judge commands separately, excusing a unittest-format
    failure only if every failure block also fails the same way on the base commit. A passed or excused command whose
    file changes the same command also makes on the base commit has them put back and recorded."""
    deadline = time.monotonic() + args.timeout
    log = pathlib.Path(args.log).resolve()
    log.parent.mkdir(parents=True, exist_ok=True)
    tested = False
    tree = full_check_receipt.current_tree(repo, log)
    head = full_check_receipt.current_head(repo)
    git_dir = script_utils.git_path(repo, ".")
    backup_folder = step_changes.backup_folder(repo)
    with tempfile.NamedTemporaryFile(dir=git_dir) as scratch, log.open("wb") as output:
        context = StepContext(
            repo=repo,
            log=log,
            scratch_path=scratch.name,
            env=env,
            base=base,
            plan=args.plan,
            run_fn=run_fn,
            timeout=args.timeout,
            tree=tree,
            head=head,
            left_out=left_out,
            output=output,
            backup_folder=backup_folder / run_id,
            reused=[],
            base_failures=[],
            base_artifacts=[],
        )
        for index, step in enumerate(steps):
            command = step.command
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                print_result(
                    NOT_RUN_TIMEOUT,
                    empty_details(),
                    left_out,
                    command=command or "pre-commit fallback",
                    label="targeted check",
                )
                return 1
            if command is None:
                if _run_pre_commit_fallback(repo, step.hook_paths, left_out, output):
                    return 1
                continue
            outcome = _check_step(context, step, context.backup_folder / str(index), remaining)
            if outcome.status:
                return outcome.status
            tested |= not step.check_only and outcome.result == PASSED and check_scope.runs_tests(command)
    full_check_receipt.write_targeted_evidence(
        repo,
        run_id,
        log,
        tree,
        base,
        args.plan,
        args.phase,
        tested,
        base_failures=context.base_failures,
        base_artifacts=context.base_artifacts,
        deferred_to_ci=deferred_to_ci,
        reused=context.reused,
    )
    return 0


_PATH_VALUE_OPTIONS = frozenset(
    {"-c", "--config", "-k", "-m", "--ignore-path", "--ignore-pattern", "--settings", "--exclude"}
)


def _runner_prefix(words):
    """(start index of runner in `words`, runner words) after wrappers and package exec prefixes, or (start, None)
    for `<pkg-manager> test [--] ...`."""
    tail = launched_command.command_after_wrappers(words)
    if not tail:
        return None
    offset = len(words) - len(tail)
    _, bare = check_scope.package_folder_split(tail)
    exec_words = check_scope.package_exec_runner(bare)
    if exec_words:
        return len(words) - len(exec_words), exec_words
    if bare and os.path.basename(bare[0]) in check_scope.PACKAGE_MANAGERS and bare[1:2] == ["test"]:
        arg_start = len(words) - len(bare) + 2
        if words[arg_start : arg_start + 1] == ["--"]:
            arg_start += 1
        return arg_start, None
    return offset, tail


def _target_arg_context(words, repo, cwd):
    """(index of first target arg, target mode, base dir for target lookup) for a simple command, else None."""
    prefix = _runner_prefix(words)
    if prefix is None:
        return None
    runner_start, runner = prefix
    if runner is None:
        return runner_start, "path", cwd

    program = os.path.basename(runner[0])
    is_python = bool(check_scope.PYTHON_PROGRAM.fullmatch(program))
    if len(runner) >= 3 and is_python and os.path.basename(runner[1]) == "manage.py" and runner[2] == "test":
        return runner_start + 3, "django", (cwd / runner[1]).parent
    if len(runner) >= 2 and program == "manage.py" and runner[1] == "test":
        return runner_start + 2, "django", (cwd / runner[0]).parent
    if len(runner) >= 2 and is_python and os.path.basename(runner[1]) == check_scope.TEST_RUNNER_SCRIPT:
        return runner_start + 2, "parallel_tests", repo / "tests/scripts"
    if len(runner) >= 3 and is_python and runner[1] == "-m":
        skip = 4 if runner[2:4] == ["ruff", "check"] else 3
        return runner_start + skip, "path", cwd
    if len(runner) >= 2 and program in ("bash", "sh"):
        return runner_start + 2, "path", cwd
    if runner[:2] in (["vitest", "run"], ["ruff", "check"]):
        return runner_start + 2, "path", cwd
    return runner_start + 1, "path", cwd


def _target_path(word, mode, target_dir):
    if mode == "django":
        return target_dir / (word.replace(".", "/") + ".py")
    if mode == "parallel_tests":
        return target_dir / word
    return target_dir / word.partition("::")[0]


def _strip_deleted_from_statement(repo, cwd, words, deleted):
    """(kept words or None, whether any word was removed, whether the whole command must be dropped)."""
    context = _target_arg_context(words, repo, cwd)
    if context is None:
        return words, False, False
    arg_start, mode, target_dir = context
    value_options = check_scope.MANAGE_TEST_VALUE_OPTIONS if mode == "django" else _PATH_VALUE_OPTIONS
    kept = list(words[:arg_start])
    removed = 0
    remaining_targets = 0
    skip_value = False
    for word in words[arg_start:]:
        if skip_value:
            kept.append(word)
            skip_value = False
            continue
        if word.startswith("-"):
            kept.append(word)
            skip_value = word in value_options
            continue
        candidate = _target_path(word, mode, target_dir)
        if candidate.resolve() in deleted:
            removed += 1
            continue
        if candidate.is_file():
            remaining_targets += 1
        kept.append(word)
    if removed == 0:
        return words, False, False
    if remaining_targets == 0:
        return None, True, True
    return kept, True, False


def _drop_deleted_targets(repo, base, commands):
    """Remove deleted-file arguments from targeted commands; drop a command whose only file targets were deleted."""
    changed = script_utils.changed_files(repo, base, with_deleted=True)
    deleted = {(repo / path).resolve() for path in changed if not (repo / path).is_file()}
    if not deleted:
        return commands
    filtered = []
    for command in commands:
        parsed = bash_ast.read_command(command)
        if not parsed.readable or not parsed.statements:
            filtered.append(command)
            continue
        if len(parsed.statements) == 1:
            cwd = pathlib.Path(coder_gate_commands.command_directory(command, str(repo)))
            kept, changed_stmt, drop = _strip_deleted_from_statement(
                repo, cwd, list(parsed.statements[0].all_words), deleted
            )
            if not drop:
                filtered.append(shlex.join(kept) if changed_stmt else command)
        elif len(parsed.statements) == 2 and parsed.statements[0].all_words[:1] == ["cd"]:
            cwd = pathlib.Path(coder_gate_commands.command_directory(command, str(repo)))
            kept, changed_stmt, drop = _strip_deleted_from_statement(
                repo, cwd, list(parsed.statements[1].all_words), deleted
            )
            if not drop:
                rebuilt = (
                    f"{shlex.join(parsed.statements[0].all_words)} {parsed.statements[1].operator} {shlex.join(kept)}"
                )
                filtered.append(rebuilt if changed_stmt else command)
        else:
            filtered.append(command)
    return filtered


def _pre_commit_plan(repo, base, env):
    changed = script_utils.changed_files(repo, base, with_deleted=True)
    changed_paths = [path for path in changed if (repo / path).is_file()]
    if not changed_paths or not (repo / pre_commit_format.PRE_COMMIT_CONFIG).is_file():
        return None
    runner = pre_commit_format.pre_commit_runner(repo, env)
    command = shlex.join([*runner, "run", "--files", *changed_paths]) if runner else None
    return TargetedStep(command, changed_paths)


def run_targeted(args, parser, source, *, run_fn):
    """Run only commands derived for changed paths and never write a full-check receipt."""
    import gate_commands

    repo = pathlib.Path(args.repo).resolve()
    base = script_utils.git_output(repo, "rev-parse", "--verify", "--end-of-options", f"{args.base}^{{commit}}")
    if not base:
        parser.error("--targeted requires --base to name a commit")
    run_id = full_check_receipt.start_targeted_evidence(repo, base, args.plan, args.phase)
    step_changes.name_left_backups(repo)
    try:
        env = gate_env.repo_check_env(repo, args.plan)
        commands = gate_commands.changed_gate_commands(repo, base, args.plan or gate_commands.NO_PLAN, args.phase, env)
        commands = _drop_deleted_targets(repo, base, commands)
        commands, left_out = targeted_phase_steps(repo, commands, args.plan, args.phase)
        commands, deferred = local_targeted_commands(repo, commands, source)
        pre_commit = _pre_commit_plan(repo, base, env)
    except (OSError, ValueError) as error:
        return parser.error(f"targeted check configuration ({args.plan or repo}): {error}")
    if not commands and pre_commit is None:
        if deferred:
            print("targeted check: deferred to CI (no local command ran)")
        else:
            print("targeted check: not run (no changed-path test or lint command resolved)")
        for entry in left_out:
            print("expected red: " + expected_red.entry_text(entry))
        tree = full_check_receipt.current_tree(repo, args.log)
        full_check_receipt.write_targeted_evidence(
            repo, run_id, args.log, tree, base, args.plan, args.phase, False, deferred_to_ci=bool(deferred)
        )
        return 0
    for command in commands:
        parsed = bash_ast.read_command(command)
        if not parsed.readable or any(statement.operator not in {"", "&&"} for statement in parsed.statements):
            parser.error(f"targeted check steps must propagate failure with &&: {command}")
        if len(check_scope.test_steps(command)) > 1:
            parser.error(f"list each targeted test command separately: {command}")
    steps = [TargetedStep(command) for command in commands]
    if pre_commit:
        steps.append(pre_commit)
    return run_targeted_steps(
        repo, steps, args, base, env, left_out, run_id, run_fn=run_fn, deferred_to_ci=bool(deferred)
    )
