#!/usr/bin/env python3
"""Run each command a plan owes once on the final tree, compare a failed test with the base, and keep the results.

    close_commands.py run <repo> (--plan <path> | --no-plan) --base <rev> [--timeout SECONDS] [--quick]
    close_commands.py problem <repo> (--plan <path> | --no-plan)
    close_commands.py answer <repo> (--plan <path> | --no-plan) --command <text> --reason <text> --by <who>
    close_commands.py triage <repo> (--plan <path> | --no-plan) [--criteria] (--none | --problem <text>...)

`run --quick` runs only the lint, search and file test items. `run` without it starts only when the triage statement
allows it (lib/close_proof.py `long_run_refusal`), runs the quick items first and stops before the long ones when one
of them is not satisfied. `run` works detached and waits up to 540 s, then exits 4; the same call joins the live run.
Exit 0 when every item is green, answered or deferred to a green CI, 1 on a failure or a stop, 3 when a command ended
with no result, 4 also while CI has not finished."""

import argparse
import contextlib
import json
import os
import pathlib
import shutil
import sys
import time
import uuid
from typing import NamedTuple

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent / folder) for folder in (".", "../lib", "../code")]

import base_environment
import base_failure_run
import close_proof
import command_cover
import command_targets
import comparison_guards
import failed_test_rerun
import failure_report
import file_lock
import full_check
import full_check_base
import full_check_receipt
import full_check_targeted
import gate_env
import github_run
import plan_format
import process_group
import script_utils
import source_paths
import step_changes
import suites_on_github
import worktree_snapshot
from test_run_output import shows_passed_test, unittest_skipped_count

SCRIPT_PATH = pathlib.Path(__file__).resolve()
RUN_STATE_GIT_PATH = "full-check/close-run.json"
RUN_LOCK_GIT_PATH = "full-check/close-run.lock"
RUN_OUTPUT_GIT_PATH = "full-check/close-run.log"
RUN_EXIT_GIT_PATH = "full-check/close-run.exit"
LOG_FOLDER_GIT_PATH = "full-check/close-logs"
WORKTREE_FOLDER_GIT_PATH = "full-check/close-run"
SNAPSHOT_REF = "refs/close-commands/snapshot"

WAIT_SECONDS = 540
CI_GRACE_SECONDS = 120
CI_POLL_SECONDS = 15
DEFAULT_COMMAND_TIMEOUT = 3600
EXIT_GREEN, EXIT_FAILED, EXIT_NO_RESULT, EXIT_STILL_RUNNING = 0, 1, 3, 4


class CloseStopError(Exception):
    """The run cannot go on."""


class NoResultError(Exception):
    """A command ended with no result, so nothing is judged."""


class SideRun(NamedTuple):
    """One rerun of the failed tests. `blocks` is {} when it passed, None when its output cannot be read."""

    blocks: dict | None
    exit_code: int
    skipped: int


class CloseRun:
    def __init__(self, checkout, base, timeout):
        self.checkout = checkout
        self.repo = checkout.repo
        self.base = base
        self.timeout = timeout
        plan_rel = os.path.relpath(checkout.plan, self.repo) if checkout.plan else None
        self.env = gate_env.repo_check_env(self.repo, plan_rel)
        self.log_folder = script_utils.required_git_path(self.repo, LOG_FOLDER_GIT_PATH)
        self.log_folder.mkdir(parents=True, exist_ok=True)
        # A shared run is settled once, however many commands stand on it.
        self.attempted = set()
        # The command whose run or judgment started last.
        self.last_attempt = None
        # Short of the caller's wait, so the caller reads the verdicts.
        self.ci_deadline = time.monotonic() + WAIT_SECONDS - CI_POLL_SECONDS

    def current(self):
        """The checkout with the tree and HEAD as they stand now; the plan is not read again."""
        tree = close_proof.work_tree_id(self.repo)
        head = full_check_receipt.current_head(self.repo)
        return self.checkout._replace(tree=tree, head=head)

    def wait_for_ci(self, commands):
        """(command, Status) of each command left to CI, polled while a run is pending or may still start."""
        started = time.monotonic()
        while True:
            checkout = self.current()
            in_grace = time.monotonic() - started < CI_GRACE_SECONDS
            statuses = []
            for command in commands:
                status = close_proof.command_status(checkout, command)
                if status.awaiting and in_grace:
                    status = status._replace(verdict=close_proof.CI_PENDING)
                statuses.append((command, status))
            pending = any(status.verdict == close_proof.CI_PENDING for _, status in statuses)
            if not pending or time.monotonic() >= self.ci_deadline:
                return statuses
            time.sleep(CI_POLL_SECONDS)

    def record(self, command, tree, verdict, reason="", log=None, *, rejudge=False, exit_code=None):
        fields = {"verdict": verdict, "reason": reason, "base": self.base, "env": self.environment_of(command)}
        fields["log"] = str(log) if log else ""
        fields["rejudge"] = rejudge
        fields["plan_digest"] = self.checkout.plan_digest
        # A later comparison of this log needs the exit code of the run that wrote it.
        if exit_code is not None:
            fields["exit"] = exit_code
        if log and command in self.checkout.shared_runs.values():
            output = pathlib.Path(log).read_text(errors="replace")
            fields["ran_labels"] = command_cover.labels_that_ran(command, self.repo, output)
        row = close_proof.append_close_row(self.repo, close_proof.RESULT_ROW, command, tree, **fields)
        return close_proof.Status(verdict, reason, row)

    def environment_of(self, command):
        return gate_env.comparable_env_hashes(command, self.env)

    def is_stale(self, status):
        """Whether the run behind the status saw another environment, or its green rests on another base."""
        from_a_run = (*close_proof.GREEN, close_proof.COVERED, close_proof.RAN)
        row = status.row
        if status.verdict not in from_a_run or not row:
            return False
        if row.get("env") != self.environment_of(row["command"]):
            return True
        rests_on_base = row["verdict"] in (close_proof.SETTLED, close_proof.FAILED_AS_BASE)
        return rests_on_base and row.get("base") != self.base

    def needs_no_run(self, command, status):
        if self.is_stale(status):
            return False
        if status.verdict != close_proof.RAN:
            return status.verdict in close_proof.SATISFIED
        items = [item for item in self.checkout.commands.owed if item.command == command]
        return all(close_proof.judged_for_item(item, status).verdict == close_proof.PASSED for item in items)

    def settle_command(self, command):
        """The Status of `command` after running or judging whatever it still misses."""
        checkout = self.current()
        tree = checkout.tree
        status = close_proof.command_status(checkout, command)
        if command in self.attempted or self.needs_no_run(command, status):
            return status
        if command in checkout.shared_runs:
            self.settle_command(checkout.shared_runs[command])
            status = close_proof.command_status(checkout, command)
            # Anything else means the shared run proves nothing for it, so the command runs itself.
            if status.verdict == close_proof.SHARED_RUN_NOT_GREEN or self.needs_no_run(command, status):
                return status
        self.attempted.add(command)
        self.last_attempt = command

        if not close_proof.is_owed(command, self.repo):
            return self.run_command(command, tree)
        setting = suites_on_github.read_setting(suites_on_github.DEFAULT_SOURCE)
        workflow = self.repo / github_run.WORKFLOW_DIR / github_run.workflow_for(self.repo)
        in_ci = full_check_base.full_suite_runs_in_ci(self.repo)
        left_out = suites_on_github.skips_check(setting, in_ci, command, self.repo, workflow.is_file())
        if left_out and in_ci:
            self.record(command, tree, close_proof.DEFERRED)
            return close_proof.command_status(checkout, command)
        if left_out:
            reason = "the suites-on-GitHub setting keeps it from running on this machine"
            return self.record(command, tree, close_proof.CANNOT_RUN, reason)

        saved = self.saved_failure(status)
        if saved:
            return self.judge(command, tree, saved, status.row["exit"])
        return self.run_command(command, tree)

    def executed(self, command):
        """The command as it runs: a shared run has to name its tests."""
        if command not in self.checkout.shared_runs.values():
            return command
        return command_targets.with_django_verbosity(command, self.repo)

    def saved_failure(self, status):
        """The log of a finished run that only its comparison with the base can still change, else None."""
        row = status.row
        if not row or "exit" not in row or not row.get("log") or not pathlib.Path(row["log"]).is_file():
            return None
        if status.verdict not in (close_proof.UNJUDGED, close_proof.FAILED) and not row.get("rejudge"):
            return None
        same_setup = row.get("env") == self.environment_of(row["command"]) and row.get("base") == self.base
        return pathlib.Path(row["log"]) if same_setup else None

    def run_command(self, command, tree):
        repo = self.repo
        run_id = uuid.uuid4().hex
        log = self.log_folder / f"{run_id}.log"
        head = script_utils.head_commit(repo)
        backup_dir = step_changes.backup_folder(repo) / f"close-{run_id}"
        dirty_files = step_changes.save_dirty_files(repo, log, backup_dir)
        print(f"close run: running `{command}`", flush=True)
        before = worktree_snapshot.take(repo)
        groups = []
        # Unbuffered, so migration output cannot glue onto a test's line. The stored environment stays self.env.
        shared = command in self.checkout.shared_runs.values()
        env = {**self.env, "PYTHONUNBUFFERED": "1"} if shared else self.env
        try:
            result, tail, details = full_check.run(
                repo,
                self.executed(command),
                str(log),
                self.timeout,
                env=env,
                base=self.base,
                targeted=True,
                on_start=groups.append,
            )
            changes = step_changes.left_by_step(repo, details)
            with process_group.stop_requests.held():
                if changes.paths:
                    self.undo_changes(command, run_id, changes, dirty_files)
                step_changes.settle_backup(dirty_files)
        except process_group.StopRequested:
            self.undo_after_stop(command, run_id, before, groups, dirty_files)
            raise
        if script_utils.head_commit(repo) != head or close_proof.work_tree_id(repo) != tree:
            raise CloseStopError(f"`{command}` changed the checked tree or HEAD")

        if result == full_check_base.NOT_RUN_TIMEOUT:
            return self.record(command, tree, close_proof.CANNOT_RUN, self.timeout_reason(), log)
        status = full_check_targeted.targeted_exit(result)
        if status == full_check_targeted.NO_RESULT_EXIT:
            raise NoResultError(result)
        if status == 2:
            print(tail)
            return self.record(command, tree, close_proof.CANNOT_RUN, result, log)
        settled = self.record_without_comparison(command, tree, details["exit_code"], status == 0, changes, log)
        if settled:
            return settled
        if status == 0:
            return self.record(command, tree, close_proof.PASSED, _edit_warning(changes), log)
        print(tail)
        if details["exit_code"] == 0:
            return self.record(command, tree, close_proof.NOT_COMPARABLE, result, log)
        self.record(command, tree, close_proof.UNJUDGED, result, log, exit_code=details["exit_code"])
        return self.judge(command, tree, log, details["exit_code"])

    def record_without_comparison(self, command, tree, exit_code, would_pass, changes, log):
        """The Status of a run that no base comparison judges: any run of a command that is no known test command, and
        a test run that ran no test. None for every other test run."""
        if not close_proof.is_owed(command, self.repo):
            warning = _edit_warning(changes)
            return self.record(command, tree, close_proof.RAN, warning, log, exit_code=exit_code)
        output = log.read_text(errors="replace")
        # A run that would not pass anyway keeps its own verdict, which a person can answer.
        judged = would_pass or close_proof.needs_passed_test(command, [])
        if exit_code == 0 and judged and not shows_passed_test(output):
            return self.record(command, tree, close_proof.FAILED, close_proof.NO_PASSED_TEST, log)
        return None

    def undo_after_stop(self, command, run_id, before, groups, dirty_files):
        """Put back what a stopped command changed. Only the first stop signal raises, so a later one cannot cut
        this short. A failure is printed, so the run still ends as stopped."""
        copies = f"your copies are under {step_changes.backup_folder(self.repo)} (close-{run_id}*)"
        if groups and not process_group.wait_until_group_gone(groups[-1], process_group.STOP_WAIT_SECONDS):
            print(f"close run: `{command}` still has processes running, nothing put back; {copies}")
            return
        kinds = zip(("changed", "rewrote_edited", "created"), worktree_snapshot.changes_since(before), strict=True)
        changes = step_changes.left_by_step(self.repo, dict(kinds))
        if not changes.paths:
            return
        try:
            self.undo_changes(command, run_id, changes, dirty_files)
        except (CloseStopError, OSError, script_utils.GitCallError) as error:
            print(f"close run: {error}; files: {', '.join(changes.paths)}; {copies}")
            return
        step_changes.settle_backup(dirty_files)

    def undo_changes(self, command, run_id, changes, dirty_files):
        """Put back what the command changed. An edit a person made during the run looks like the command's own, so
        what is undone is kept."""
        repo = self.repo
        kept_dir = step_changes.backup_folder(repo) / f"close-{run_id}-undone"
        uncopied = step_changes.copy_before_put_back(repo, changes.paths, kept_dir)
        if uncopied:
            raise CloseStopError(f"`{command}` changed files that cannot be copied: {', '.join(uncopied)}")
        print(f"close run: what these files held before the put-back is in {kept_dir}")
        problem = step_changes.put_back(repo, changes, dirty_files)
        if problem:
            raise CloseStopError(f"`{command}` changed files that cannot be put back: {problem}")
        print(f"close run: put back the files the command changed: {', '.join(changes.paths)}")

    def judge(self, command, tree, log, exit_code):
        """The failed tests run alone first; the whole command on the base only when that does not settle it."""
        output = log.read_text(errors="replace")
        # The base and the rerun print at the run's verbosity.
        executed = self.executed(command)
        rejudge = False
        no_result = None
        try:
            verdict, reason = self.compare_failed_tests(executed, output)
        except TimeoutError:
            verdict = close_proof.NOT_COMPARABLE
            reason = f"the comparison with the base: {self.timeout_reason()}"
            rejudge = True
        except (OSError, shutil.Error) as error:
            verdict = close_proof.NOT_COMPARABLE
            reason = f"`{command}` could not be compared with the base: {_copy_failure(error)}"
        except NoResultError as error:
            verdict, reason, no_result = None, "", error

        if verdict != close_proof.SETTLED:
            judgment = self.base_judgment(executed, output, exit_code)
            if judgment and judgment.excused:
                verdict, rejudge = close_proof.FAILED_AS_BASE, False
                reason = "; ".join(judgment.entry["tests"])
            elif no_result:
                raise no_result
            elif judgment and verdict != close_proof.FAILED:
                only_here = judgment.difference == base_failure_run.ONLY_HERE
                verdict = close_proof.FAILED if only_here else close_proof.NOT_COMPARABLE
                reason = f"`{command}` {judgment.note}"

        if verdict in close_proof.GREEN:
            verdict, reason = self.checked_green(command, verdict, reason)
        return self.record(command, tree, verdict, reason, log, rejudge=rejudge, exit_code=exit_code)

    def checked_green(self, command, verdict, reason):
        """(verdict, reason) of a green comparison: refused when the base run would not use the base's code, else with
        the changed test setup named."""
        problem = comparison_guards.failure_comparison_problem(self.repo, self.base, command, self.env)
        if problem:
            return close_proof.NOT_COMPARABLE, f"`{command}` could not be compared with the base: {problem}"
        changed = comparison_guards.changed_test_setup(self.repo, self.base)
        if changed:
            reason = f"{reason}; the branch changed {', '.join(changed)}"
        return verdict, reason

    def base_judgment(self, command, output, exit_code):
        """The whole command compared with the base, None when it runs no test."""
        try:
            return base_failure_run.judge_against_base(
                self.repo, command, output, exit_code, self.base, self.timeout, self.env, full_check.run
            )
        except base_failure_run.BaseRunNoResultError as error:
            raise NoResultError(str(error)) from error

    def timeout_reason(self):
        return f"it did not finish within {self.timeout} s; run again with a longer --timeout"

    def compare_failed_tests(self, command, output):
        """(verdict, reason) after running only the failed tests on the final tree and on the base, side by side."""
        not_compared = f"`{command}` could not be compared with the base"
        folders = base_environment.ignored_folders(self.repo)
        left_out = [folder for folder in folders if source_paths.is_environment_folder(folder)]
        original = failure_report.read_unittest(self.repo, output, left_out).blocks
        selectors = failed_test_rerun.failed_tests(command, output, self.repo)
        if not original or not selectors:
            return close_proof.NOT_COMPARABLE, f"{not_compared}: its failed tests cannot be named"
        narrowed = command_targets.replace_targets(command, self.repo, selectors)
        if narrowed is None or str(self.repo) in narrowed:
            return close_proof.NOT_COMPARABLE, f"{not_compared}: its failed tests cannot be run alone"
        ignored = base_environment.survey_ignored(self.repo)
        if ignored.refusal:
            return close_proof.NOT_COMPARABLE, f"{not_compared}: {ignored.refusal}"

        print(f"close run: rerunning only the failed tests: `{narrowed}`", flush=True)
        with _comparison_worktrees(self.repo, self.base, command, ignored) as worktrees:
            sides = [self.failures_in(worktree, narrowed, left_out) for worktree in worktrees]
        if any(side.blocks is None for side in sides):
            return close_proof.NOT_COMPARABLE, f"{not_compared}: the rerun's output cannot be read test by test"

        branch, base = sides
        differing = sorted(
            title
            for title in {*original, *branch.blocks, *base.blocks}
            if branch.blocks.get(title) != base.blocks.get(title)
            or branch.blocks.get(title) not in (None, original.get(title))
        )
        if differing:
            new_here = failure_report.tests_failing_only_on_branch(branch.blocks, base.blocks)
            verdict = close_proof.FAILED if new_here else close_proof.NOT_COMPARABLE
            return verdict, "differs from the base: " + "; ".join(differing)
        if branch.exit_code != base.exit_code:
            codes = f"exits {branch.exit_code} here and {base.exit_code} on the base"
            return close_proof.NOT_COMPARABLE, f"{not_compared}: the rerun {codes}"
        # A skip leaves no block, so the test would read as passing on both sides.
        if branch.skipped and any(title not in branch.blocks for title in original):
            return close_proof.NOT_COMPARABLE, f"{not_compared}: the rerun skipped a test that had failed"
        # Both sides had this branch's copy, so a file the branch generated makes them fail alike.
        if ignored.files and branch.blocks:
            return close_proof.NOT_COMPARABLE, f"{not_compared}: the rerun had the checkout's ignored files"
        return close_proof.SETTLED, "; ".join(sorted(original))

    def failures_in(self, worktree, command, left_out):
        """The SideRun of one run in `worktree`."""
        log = worktree.parent / f"{worktree.name}.log"
        result, _tail, details = full_check.run(
            worktree, command, str(log), self.timeout, env=self.env, base=self.base, targeted=True
        )
        status = full_check_targeted.targeted_exit(result)
        if result == full_check_base.NOT_RUN_TIMEOUT:
            raise TimeoutError(result)
        if status == full_check_targeted.NO_RESULT_EXIT:
            raise NoResultError(result)
        # A message can hold the worktree's own path; both sides must read as the checkout.
        output = log.read_text(errors="replace").replace(str(worktree), str(self.repo))
        skipped = unittest_skipped_count(output)
        if status == 0:
            return SideRun({}, 0, skipped)
        blocks = failure_report.read_unittest(self.repo, output, left_out).blocks
        return SideRun(blocks, details["exit_code"], skipped)


def _edit_warning(changes):
    if not changes.changed:
        return ""
    changed = ", ".join(sorted(changes.changed))
    return f"may include an edit made during the run; it left these changed: {changed}"


def _copy_failure(error):
    """The paths a failed copy names; shutil.Error carries (source, target, why) for each."""
    if isinstance(error, shutil.Error):
        return "; ".join(f"{source}: {why}" for source, _target, why in error.args[0][:3])
    return str(error)


@contextlib.contextmanager
def _comparison_worktrees(repo, base, command, ignored):
    """A detached worktree of the final tree, uncommitted work included, and one of the base."""
    folder = script_utils.required_git_path(repo, WORKTREE_FOLDER_GIT_PATH)
    folder.mkdir(parents=True, exist_ok=True)
    base_failure_run.sweep_leftovers(repo, folder)
    links = base_environment.named_links(repo, command)
    snapshot = worktree_snapshot.save_snapshot(repo, SNAPSHOT_REF)
    worktrees = []
    try:
        for commit in (snapshot, base):
            worktree = folder.resolve() / uuid.uuid4().hex
            added = script_utils.run_git(repo, "worktree", "add", "--detach", str(worktree), commit)
            if added.returncode != 0:
                raise CloseStopError(f"no comparison worktree was made: {added.stderr.strip()}")
            worktrees.append(worktree)
            base_environment.fill_worktree(repo, worktree, ignored, links)
        yield worktrees
    finally:
        for worktree in worktrees:
            base_failure_run.remove_worktree(repo, worktree)
        script_utils.run_git(repo, "update-ref", "-d", SNAPSHOT_REF)


def run_owed_commands(repo, plan, base, timeout, quick):
    """The worker's run of the owed items, the quick ones first; with `quick`, only those."""
    checkout = close_proof.read_checkout(repo, plan)
    commands = checkout.commands
    if not commands.owed and not commands.blocked:
        print("close run: no plan command is owed")
    items = commands.quick if quick else commands.owed
    for command in dict.fromkeys(item.command for item in items):
        print(f"owed: `{command}`")
    for command in commands.moved:
        print(f"not owed, its phase moved: `{command}`")
    for item in commands.not_owed:
        print(f"not owed, {item}")
    for line in commands.blocked:
        print(f"close run: {line}")

    code = EXIT_FAILED if commands.blocked else EXIT_GREEN
    if not items:
        return code

    close_run = CloseRun(checkout, base, timeout)
    step_changes.name_left_backups(repo)
    quick_code = _settle_owed(close_run, commands.quick, EXIT_GREEN)
    if quick or not commands.long:
        return quick_code or code
    if quick_code != EXIT_GREEN:
        print("close run: the long commands do not start: a quick check above is not satisfied")
        return quick_code
    return _settle_owed(close_run, commands.long, code)


def _settle_owed(close_run, items, code):
    waiting = {}
    without_result = {}
    for item in items:
        command = item.command
        run = close_run.checkout.shared_runs.get(command, command)
        if run in without_result:
            print(f"close run: no result: `{command}` ({without_result[run]})", flush=True)
            continue
        try:
            status = close_run.settle_command(command)
        except NoResultError as error:
            print(f"close run: no result: `{command}` ({error})", flush=True)
            without_result[close_run.last_attempt] = error
            code = code or EXIT_NO_RESULT
            continue
        if status.verdict == close_proof.CI_PENDING or status.awaiting:
            waiting[command] = None
            continue
        status = close_proof.judged_for_item(item, status)
        print(close_proof.status_line(command, status), flush=True)
        code = _exit_after(code, status)
    # Waited for last, so CI never delays a command that runs here.
    for command, status in close_run.wait_for_ci(waiting):
        print(close_proof.status_line(command, status), flush=True)
        code = _exit_after(code, status)
    return code


def _exit_after(code, status):
    if status.verdict == close_proof.CI_PENDING:
        return code or EXIT_STILL_RUNNING
    if status.verdict not in close_proof.SATISFIED:
        return EXIT_FAILED
    return code


def run_worker(args, repo, plan, base):
    try:
        with process_group.stop_requests.raising():
            return run_owed_commands(repo, plan, base, args.timeout, args.quick)
    except process_group.StopRequested:
        print("close run: stopped by a signal")
        return EXIT_NO_RESULT


def start_or_join(repo, plan, argv, quick):
    """Start the detached worker, or join the live one, and wait for it. A join is never refused: the live run may be
    changing the tree."""
    state_path = script_utils.required_git_path(repo, RUN_STATE_GIT_PATH)
    output_path = script_utils.required_git_path(repo, RUN_OUTPUT_GIT_PATH)
    exit_path = script_utils.required_git_path(repo, RUN_EXIT_GIT_PATH)
    state_path.parent.mkdir(parents=True, exist_ok=True)
    with file_lock.hold_exclusive(script_utils.required_git_path(repo, RUN_LOCK_GIT_PATH), 30):
        live = None
        if state_path.is_file():
            state = json.loads(state_path.read_text())
            live = process_group.DetachedProcess(state["watcher_pid"], str(exit_path), state["command_pid"])
            if live.has_ended():
                live = None
            elif state["argv"] != argv:
                raise CloseStopError(f"another close run is live: {' '.join(state['argv'])}")
        if live is None:
            refusal = ""
            if not quick:
                checkout = close_proof.read_checkout(repo, plan)
                refusal = close_proof.long_run_refusal(checkout)
            if refusal:
                raise CloseStopError(f"the long tests do not start: {refusal}")
            with output_path.open("wb") as output:
                worker = [sys.executable, "-u", str(SCRIPT_PATH), *argv, "--worker"]
                live = process_group.start_detached(worker, str(repo), output.fileno(), output.fileno(), exit_path)
            state = {"argv": argv, "watcher_pid": live.watcher_pid, "command_pid": live.command_pid}
            script_utils.write_json_atomically(state_path, state)

    deadline = time.monotonic() + WAIT_SECONDS
    while not live.has_ended() and time.monotonic() < deadline:
        time.sleep(0.2)
    ended = live.has_ended()
    print(output_path.read_text(errors="replace"), end="")
    if not ended:
        print("close run: still running; repeat the same command to join it")
        return EXIT_STILL_RUNNING
    code = process_group.detached_returncode(exit_path)
    return code if code in (EXIT_GREEN, EXIT_FAILED, EXIT_STILL_RUNNING) else EXIT_NO_RESULT


def report_problem(repo, plan):
    checkout = close_proof.read_checkout(repo, plan)
    for item in checkout.commands.owed:
        status = close_proof.item_status(checkout, item)
        print(close_proof.status_line(item.command, status))
    problem = close_proof.checkout_problem(checkout)
    if problem:
        print(problem)
        return EXIT_FAILED
    if not checkout.commands.owed:
        print("close run: no plan command is owed")
    return EXIT_GREEN


def record_answer(repo, plan, args):
    checkout = close_proof.read_checkout(repo, plan)
    if args.command not in [*checkout.commands.commands, *checkout.shared_runs.values()]:
        raise CloseStopError(f"the plan owes no command `{args.command}`")
    status = close_proof.command_status(checkout, args.command)
    # An unfinished CI run takes an answer too, though nothing asks for one.
    if status.verdict not in (*close_proof.ANSWERABLE, close_proof.CI_PENDING):
        allowed = " or ".join(close_proof.ANSWERABLE)
        raise CloseStopError(f"only a command that is {allowed} takes an answer; {args.command!r} is {status.verdict}")
    if not args.reason.strip() or not args.by.strip():
        raise CloseStopError("an answer needs a reason and who gave it")
    fields = {"reason": args.reason, "by": args.by, "plan_digest": checkout.plan_digest}
    close_proof.append_close_row(repo, close_proof.ANSWER_ROW, args.command, checkout.tree, **fields)
    print(f"{close_proof.ANSWERED}: `{args.command}` ({args.by}: {args.reason})")
    return EXIT_GREEN


def state_triage(repo, args):
    close_proof.record_triage(repo, args.criteria, args.problem)
    print(f"triage recorded, open problems: {'; '.join(args.problem) or 'none'}")
    return EXIT_GREEN


def command_arguments(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    verbs = parser.add_subparsers(dest="verb", required=True)
    for verb in ("run", "problem", "answer", "triage"):
        sub = verbs.add_parser(verb)
        sub.add_argument("repo")
        named = sub.add_mutually_exclusive_group(required=True)
        named.add_argument("--plan")
        named.add_argument("--no-plan", action="store_true")
        if verb == "run":
            sub.add_argument("--base", required=True)
            sub.add_argument("--timeout", type=int, default=DEFAULT_COMMAND_TIMEOUT)
            sub.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
            sub.add_argument("--quick", action="store_true", help="run only the lint, search and file test items")
        elif verb == "triage":
            sub.add_argument("--criteria", action="store_true", help="the close has criteria")
            statement = sub.add_mutually_exclusive_group(required=True)
            statement.add_argument("--none", action="store_true", help="no known problem can change code")
            statement.add_argument("--problem", nargs="+", action="extend", default=[])
        elif verb == "answer":
            sub.add_argument("--command", required=True)
            sub.add_argument("--reason", required=True)
            sub.add_argument("--by", required=True)
    return parser.parse_args(argv)


def run_verb(args, argv):
    repo = script_utils.repo_root(args.repo)
    if repo is None:
        raise CloseStopError(f"not a Git checkout: {args.repo}")
    repo = pathlib.Path(repo).resolve()
    plan = None
    if args.plan:
        plan = repo / args.plan
        if not plan.is_file():
            raise CloseStopError(f"no plan file at {plan}")
    if args.verb == "problem":
        return report_problem(repo, plan)
    if args.verb == "answer":
        return record_answer(repo, plan, args)
    if args.verb == "triage":
        return state_triage(repo, args)

    base = script_utils.git_output(repo, "rev-parse", "--verify", "--end-of-options", f"{args.base}^{{commit}}")
    if not base:
        raise CloseStopError(f"--base names no commit: {args.base}")
    if args.worker:
        return run_worker(args, repo, plan, base)
    return start_or_join(repo, plan, argv, args.quick)


def main(argv):
    args = command_arguments(argv)
    try:
        return run_verb(args, [word for word in argv if word != "--worker"])
    except (
        CloseStopError,
        OSError,
        ValueError,
        plan_format.PlanFormatError,
        script_utils.GitCallError,
        file_lock.LockTimeoutError,
        worktree_snapshot.WorkTreeTreeError,
        process_group.DetachedStartError,
    ) as error:
        print(f"close run: stop: {error}")
        return EXIT_FAILED


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
