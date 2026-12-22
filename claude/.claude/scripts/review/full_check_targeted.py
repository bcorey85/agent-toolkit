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
import command_targets
import expected_red
import file_lock
import format_files
import full_check_receipt
import gate_env
import github_run
import launched_command
import pre_commit_format
import process_group
import script_utils
import step_changes
import suites_on_github
import worktree_snapshot
from full_check_base import (
    CHECK_COMMAND_ERROR_PREFIX,
    CHECK_ONLY_PASSED,
    NO_RESULT_EXIT,
    NO_RESULT_RESULTS,
    NOT_RUN_INTERRUPTED,
    NOT_RUN_TIMEOUT,
    PASSED,
    empty_details,
    full_suite_runs_in_ci,
    is_environment_gap_result,
    is_setup_fault_result,
    print_result,
)

TARGETED_LOCK_GIT_PATH = "full-check/targeted.lock"
# What a lint or type step that passed prints in a repo that runs no suite in CI.
NO_CI_CHECK_PASSED = "passed (check only)"


class BaseRunNoResultError(Exception):
    """A base run the check's verdict needs timed out or was killed, so the check has no result."""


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
    if result in NO_RESULT_RESULTS:
        return NO_RESULT_EXIT
    if (
        is_setup_fault_result(result)
        or is_environment_gap_result(result)
        or result.startswith(CHECK_COMMAND_ERROR_PREFIX)
    ):
        return 2
    return 1


def targeted_setup_failed(check):
    return check["exit_code"] == 2 and _runs_targeted_check(check["cmd"])


def targeted_no_result(check):
    """Whether a targeted check ended with neither a pass nor a failure."""
    exit_code = check["exit_code"]
    no_result = exit_code == NO_RESULT_EXIT or process_group.is_stop_exit(exit_code)
    return no_result and _runs_targeted_check(check["cmd"])


def _runs_targeted_check(command):
    parsed = bash_ast.read_command(command)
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
    if found.unfinished == NOT_RUN_INTERRUPTED:
        raise BaseRunNoResultError(found.reason)
    if found.row is None:
        return BaseJudgment(False, None, None, f"targeted check: {found.reason}")

    row = found.row
    if row["blocks"] is None:
        note = "targeted check: the base run of this command had no failure blocks to compare"
        return BaseJudgment(False, None, None, note)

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
    if found.unfinished:
        raise BaseRunNoResultError(found.reason)
    if found.row is None:
        return ArtifactJudgment(False, None, f"targeted check: {found.reason}")

    row = found.row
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
        target.parent.mkdir(parents=True, exist_ok=True)
        _remove_path(target)
        os.symlink(old_payload, target)
        return
    is_regular = target.is_file() and not target.is_symlink()
    bytes_differ = not is_regular or target.read_bytes() != old_payload
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.is_symlink() or target.is_dir():
        _remove_path(target)
    if bytes_differ:
        script_utils.write_text_atomically(target, old_payload)
    os.chmod(target, old_mode)


def _restore_modified_files(repo, saved, before, backup_dir):
    """Put back what differs after the pre-commit step, and return (paths put back, paths that could not be copied).
    A person's edit cannot be told from a hook's change, so every file is copied first, and one failed copy leaves all
    of them as they are."""
    changed, _rewrote, _created = worktree_snapshot.changes_since(before)
    differing = [rel for rel, entry in saved.items() if _snapshot_entry(repo / rel) != entry]
    extra = [path for path in changed if path not in saved]
    paths = sorted([*differing, *extra])
    if not paths:
        return [], []

    uncopied = step_changes.copy_before_put_back(repo, paths, backup_dir)
    if uncopied:
        names = ", ".join(uncopied)
        print(f"targeted check: could not copy files before putting them back, nothing put back: {names}")
        return [], uncopied

    print(f"targeted check: putting back pre-commit step changes, copies in {backup_dir}: {', '.join(paths)}")
    for rel in differing:
        _restore_one_entry(repo, rel, saved[rel])
    worktree_snapshot.restore_from_index(repo, extra)
    return paths, []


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


def _run_step(context, step, backup_dir, remaining):
    repo = context.repo
    before = worktree_snapshot.take(repo) if step.check_only else None
    saved = _snapshot_files(repo, step.hook_paths, before) if step.check_only else None
    restored, uncopied = [], []
    restores = saved is not None
    try:
        result, tail, details = context.run_fn(
            repo,
            step.command,
            context.scratch_path,
            remaining,
            env=context.env,
            base=context.base,
            targeted=True,
            check_only=step.check_only,
        )
        # With no result, an edit made meanwhile cannot be told from the hooks' change.
        restores = restores and targeted_exit(result) != NO_RESULT_EXIT
    except process_group.StopRequested:
        restores = False
        raise
    finally:
        if restores:
            restored, uncopied = _restore_modified_files(repo, saved, before, backup_dir)
    if uncopied:
        result = "failed (could not copy files before putting them back)"
    if restored:
        for kind in ("changed", "rewrote_edited"):
            details[kind] = [path for path in details.get(kind, ()) if path not in restored]
        if targeted_exit(result) == 0:
            result = "failed (pre-commit hooks modified files)"
    return result, tail, details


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
    _report_step(repo, result, details, context.left_out, step.command, judgment)
    return StepOutcome(None, result)


def _judge_step(context, step, result, tail, details, changes, dirty_files):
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
    _report_step(repo, result, details, left_out, command, judgment)
    if status and not excused:
        print(tail)
        return status
    return _tree_change_status(context, step, changes, dirty_files)


def _run_fresh_step(context, step, state, backup_dir, remaining):
    """Run `step`, judge it and record it for a later check. The pre-commit step restores its own files and is not
    recorded."""
    repo = context.repo
    dirty_files = None if step.check_only else step_changes.save_dirty_files(repo, context.log, backup_dir)
    try:
        result, tail, details = _run_step(context, step, backup_dir, remaining)
        changes = step_changes.left_by_step(repo, details)
        _append_step_log(context, step.command)

        finished = None
        if not step.check_only and result != NOT_RUN_TIMEOUT:
            output = pathlib.Path(context.scratch_path).read_text(errors="replace")
            exit_code = details.get("exit_code")
            finished = command_runs.finished_run(repo, exit_code, output, changes.changed, changes.created)
        status = _judge_step(context, step, result, tail, details, changes, dirty_files)
        # Recorded after the put-back: a row is written only for a tree that is as it was before the run.
        if finished:
            command_runs.record_finished_run(command_runs.TARGETED_CHECK, state, finished)
    finally:
        # A stopped step still needs its saved edits kept and named.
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


def _check_started_step(context, step, backup_dir, remaining):
    """_check_step, putting back what a step that ends with no result deleted."""
    before = worktree_snapshot.take(context.repo)
    try:
        outcome = _check_step(context, step, backup_dir, remaining)
    except BaseRunNoResultError as error:
        print(f"targeted check: {error}")
        outcome = StepOutcome(NO_RESULT_EXIT, "")
    except process_group.StopRequested:
        _put_back_deleted(context, before)
        raise
    if outcome.status == NO_RESULT_EXIT:
        _put_back_deleted(context, before)
    return outcome


def _put_back_deleted(context, before):
    """Only a deleted file that was clean is safe to put back after a step with no result: an edit made meanwhile cannot
    be told from the suite's change. The other changed paths are named."""
    try:
        restored = worktree_snapshot.restore_deleted(before)
    except (OSError, script_utils.GitCallError) as error:
        print(f"targeted check: could not put deleted files back: {error}")
        restored = []
    if restored:
        print("targeted check: put back files the unfinished command deleted: " + ", ".join(restored))

    changed, rewrote_edited, created = worktree_snapshot.changes_since(before)
    paths = {*changed, *rewrote_edited, *created}
    left = sorted(path for path in paths if (context.repo / path).resolve() != context.log)
    if left:
        print("targeted check: changed since the command began: " + ", ".join(left))


def _reuse_entry(command, row):
    """Print that `row` stood in for a run of `command`, and return its evidence entry."""
    ran_at = datetime.datetime.fromtimestamp(row["at"], datetime.timezone.utc).isoformat(timespec="seconds")
    print(f"targeted check: reused the {row['source']} run of {ran_at}: {command}")
    return {"command": command, "run_id": row["run_id"], "source": row["source"], "at": row["at"]}


def _shown_result(repo, result):
    if result == CHECK_ONLY_PASSED and not full_suite_runs_in_ci(repo):
        return NO_CI_CHECK_PASSED
    return result


def _report_step(repo, result, details, left_out, command, judgment):
    shown = _shown_result(repo, result)
    print_result(shown, details, left_out, command=command, label="targeted check")
    if judgment and not judgment.excused:
        print(judgment.note)


def _run_pre_commit_fallback(repo, changed_paths, left_out, output):
    problems = format_files.pre_commit_fallback_problems(str(repo), changed_paths)
    if not problems:
        shown = _shown_result(repo, CHECK_ONLY_PASSED)
        print_result(shown, empty_details(), left_out, command="pre-commit fallback", label="targeted check")
        return 0
    for command, problem_output in problems:
        output.write(f"$ {command}\n{problem_output}\n\n".encode())
    print_result("failed (exit 1)", empty_details(), left_out, command=problems[0][0], label="targeted check")
    for command, problem_output in problems:
        print(f"$ {command}\n{problem_output}")
    return 1


def run_targeted_steps(
    repo, steps, args, base, env, left_out, run_id, *, run_fn, deferred_to_ci=False, untested_code=()
):
    """Check the deadline before each step and give executable steps the remaining time. Base comparisons and
    fallback lint use separate timeouts. Keep one log and judge commands separately, excusing a unittest-format
    failure only if every failure block also fails the same way on the base commit. A passed or excused command whose
    file changes the same command also makes on the base commit has them put back and recorded. A step with no result
    ends the check with NO_RESULT_EXIT and no completion row."""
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
                return NO_RESULT_EXIT
            if command is None:
                if _run_pre_commit_fallback(repo, step.hook_paths, left_out, output):
                    return 1
                continue
            outcome = _check_started_step(context, step, context.backup_folder / str(index), remaining)
            if outcome.status:
                return outcome.status
            tested |= not step.check_only and outcome.result == PASSED and check_scope.runs_tests(command)
    process_group.stop_requests.ignore()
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
        untested_code=untested_code,
    )
    return 0


def _drop_deleted_targets(repo, base, commands):
    """Remove deleted-file arguments from targeted commands; drop a command whose only file targets were deleted."""
    changed = script_utils.changed_files(repo, base, with_deleted=True)
    deleted = {(repo / path).resolve() for path in changed if not (repo / path).is_file()}
    if not deleted:
        return commands
    filtered = []
    for command in commands:
        parsed = bash_ast.read_command(command)
        statement = command_targets.runner_statement(parsed) if parsed.readable else None
        if statement is None:
            filtered.append(command)
            continue
        cwd = pathlib.Path(coder_gate_commands.command_directory(command, str(repo)))
        words = list(statement.all_words)
        kept, changed_stmt, drop = command_targets.strip_deleted_from_statement(repo, cwd, words, deleted)
        if drop:
            continue
        if not changed_stmt:
            filtered.append(command)
            continue
        rebuilt = shlex.join(kept)
        if statement is not parsed.statements[0]:
            cd_step = shlex.join(parsed.statements[0].all_words)
            rebuilt = f"{cd_step} {statement.operator} {rebuilt}"
        filtered.append(rebuilt)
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
    """Run only commands derived for changed paths and never write a full-check receipt. One targeted check of a repo
    runs at a time, and a stop signal ends it with no result."""
    repo = pathlib.Path(args.repo).resolve()
    base = script_utils.git_output(repo, "rev-parse", "--verify", "--end-of-options", f"{args.base}^{{commit}}")
    if not base:
        parser.error("--targeted requires --base to name a commit")
    try:
        lock_path = script_utils.required_git_path(repo, TARGETED_LOCK_GIT_PATH)
    except OSError as error:
        parser.error(str(error))
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with process_group.stop_requests.raising(), file_lock.hold_exclusive(lock_path, args.timeout):
            return _run_locked(args, parser, source, repo, base, run_fn)
    except file_lock.LockTimeoutError as error:
        print(f"targeted check: not run (another targeted check is still running): {error}")
    except process_group.StopRequested:
        print(f"targeted check: {NOT_RUN_INTERRUPTED}")
    return NO_RESULT_EXIT


def _run_locked(args, parser, source, repo, base, run_fn):
    import gate_commands

    run_id = full_check_receipt.start_targeted_evidence(repo, base, args.plan, args.phase)
    step_changes.name_left_backups(repo)
    try:
        env = gate_env.repo_check_env(repo, args.plan)
        plan = args.plan or gate_commands.NO_PLAN
        derived = gate_commands.changed_gate_commands(repo, base, plan, args.phase, env)
        commands = _drop_deleted_targets(repo, base, derived.commands)
        commands, left_out = targeted_phase_steps(repo, commands, args.plan, args.phase)
        commands, deferred = local_targeted_commands(repo, commands, source)
        pre_commit = _pre_commit_plan(repo, base, env)
    except (OSError, ValueError) as error:
        return parser.error(f"targeted check configuration ({args.plan or repo}): {error}")
    for line in derived.notes(commands):
        print(f"targeted check: {line}")
    untested_code = derived.untested_code(commands)
    if not commands and pre_commit is None:
        if deferred:
            print("targeted check: deferred to CI (no local command ran)")
        else:
            print("targeted check: not run (no changed-path test or lint command resolved)")
        for entry in left_out:
            print("expected red: " + expected_red.entry_text(entry))
        tree = full_check_receipt.current_tree(repo, args.log)
        process_group.stop_requests.ignore()
        full_check_receipt.write_targeted_evidence(
            repo,
            run_id,
            args.log,
            tree,
            base,
            args.plan,
            args.phase,
            False,
            deferred_to_ci=bool(deferred),
            untested_code=untested_code,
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
        repo,
        steps,
        args,
        base,
        env,
        left_out,
        run_id,
        run_fn=run_fn,
        deferred_to_ci=bool(deferred),
        untested_code=untested_code,
    )
