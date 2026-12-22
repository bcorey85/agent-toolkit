#!/usr/bin/env python3
"""Run each test command a plan owes once on the final tree, compare a failure with the base, and keep the results.

    close_commands.py run <repo> (--plan <path> | --no-plan) --base <rev> [--timeout SECONDS]
    close_commands.py problem <repo> (--plan <path> | --no-plan)
    close_commands.py answer <repo> (--plan <path> | --no-plan) --command <text> --reason <text> --by <who>

`run` works detached and waits up to 540 s, then exits 4; the same call joins the live run. Exit 0 when every command
is green, answered or deferred to a green CI, 1 on a failure or a stop, 3 when a command ended with no result, 4 also
while CI has not finished."""

import argparse
import contextlib
import json
import os
import pathlib
import shutil
import sys
import time
import uuid

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent / folder) for folder in (".", "../lib", "../code")]

import base_failure_run
import check_output
import check_scope
import close_proof
import coder_gate_commands
import command_cover
import command_targets
import editable_installs
import failed_test_rerun
import file_lock
import full_check
import full_check_base
import full_check_targeted
import gate_env
import github_run
import lint_commands
import plan_format
import process_group
import script_utils
import step_changes
import suites_on_github
import worktree_snapshot

SCRIPT_PATH = pathlib.Path(__file__).resolve()
RUN_STATE_GIT_PATH = "full-check/close-run.json"
RUN_LOCK_GIT_PATH = "full-check/close-run.lock"
RUN_OUTPUT_GIT_PATH = "full-check/close-run.log"
RUN_EXIT_GIT_PATH = "full-check/close-run.exit"
LOG_FOLDER_GIT_PATH = "full-check/close-logs"
WORKTREE_FOLDER_GIT_PATH = "full-check/close-run"
SNAPSHOT_REF = "refs/close-commands/snapshot"
# Linked into a comparison worktree, never copied.
ENVIRONMENT_FOLDERS = frozenset({".venv", "venv", "node_modules"})
CACHE_FOLDER = "__pycache__"
SCRIPT_RUNNERS = frozenset({"npm", "pnpm", "yarn", "bun", "make"})
LINT_SCRIPT_WORDS = frozenset({"lint", "typecheck", "type-check"})

WAIT_SECONDS = 540
CI_GRACE_SECONDS = 120
CI_POLL_SECONDS = 15
DEFAULT_COMMAND_TIMEOUT = 3600
EXIT_GREEN, EXIT_FAILED, EXIT_NO_RESULT, EXIT_STILL_RUNNING = 0, 1, 3, 4


class CloseStopError(Exception):
    """The run cannot go on."""


class NoResultError(Exception):
    """A command ended with no result, so nothing is judged."""


class CloseRun:
    def __init__(self, repo, plan, base, timeout):
        self.repo = repo
        self.plan = plan
        self.base = base
        self.timeout = timeout
        plan_rel = os.path.relpath(plan, repo) if plan else None
        self.env = gate_env.repo_check_env(repo, plan_rel)
        self.env_digest = gate_env.env_digest(self.env)
        self.log_folder = script_utils.required_git_path(repo, LOG_FOLDER_GIT_PATH)
        self.log_folder.mkdir(parents=True, exist_ok=True)
        owed = close_proof.plan_commands(repo, plan).owed
        self.shared_runs = command_cover.shared_runs(owed, repo)
        # A shared run is settled once, however many commands stand on it.
        self.attempted = set()
        # The command whose run or judgment started last.
        self.last_attempt = None
        # Short of the caller's wait, so the caller reads the verdicts.
        self.ci_deadline = time.monotonic() + WAIT_SECONDS - CI_POLL_SECONDS

    def wait_for_ci(self, commands):
        """(command, Status) of each command left to CI, polled while a run is pending or may still start."""
        started = time.monotonic()
        while True:
            tree = close_proof.work_tree_id(self.repo)
            in_grace = time.monotonic() - started < CI_GRACE_SECONDS
            statuses = []
            for command in commands:
                status = close_proof.command_status(self.repo, self.plan, command, tree)
                if status.awaiting and in_grace:
                    status = status._replace(verdict=close_proof.CI_PENDING)
                statuses.append((command, status))
            pending = any(status.verdict == close_proof.CI_PENDING for _, status in statuses)
            if not pending or time.monotonic() >= self.ci_deadline:
                return statuses
            time.sleep(CI_POLL_SECONDS)

    def record(self, command, tree, verdict, reason="", log=None, *, rejudge=False):
        fields = {"verdict": verdict, "reason": reason, "base": self.base, "env_digest": self.env_digest}
        fields["log"] = str(log) if log else ""
        fields["rejudge"] = rejudge
        if log and command in self.shared_runs.values():
            output = pathlib.Path(log).read_text(errors="replace")
            fields["ran_labels"] = command_cover.labels_that_ran(command, self.repo, output)
        close_proof.append_close_row(self.repo, close_proof.RESULT_ROW, command, tree, **fields)
        return close_proof.Status(verdict, reason)

    def settle_command(self, command):
        """The Status of `command` after running or judging whatever it still misses."""
        tree = close_proof.work_tree_id(self.repo)
        status = close_proof.command_status(self.repo, self.plan, command, tree)
        if status.verdict in close_proof.SATISFIED or command in self.attempted:
            return status
        if status.verdict == close_proof.SHARED_RUN_NOT_GREEN:
            self.settle_command(self.shared_runs[command])
            status = close_proof.command_status(self.repo, self.plan, command, tree)
            # Anything else means the shared run proves nothing for it, so the command runs itself.
            if status.verdict in (*close_proof.SATISFIED, close_proof.SHARED_RUN_NOT_GREEN):
                return status
        self.attempted.add(command)
        self.last_attempt = command

        if close_proof.shape_refusal(command):
            return status
        setting = suites_on_github.read_setting(suites_on_github.DEFAULT_SOURCE)
        workflow = self.repo / github_run.WORKFLOW_DIR / github_run.workflow_for(self.repo)
        in_ci = full_check_base.full_suite_runs_in_ci(self.repo)
        left_out = suites_on_github.skips_check(setting, in_ci, command, self.repo, workflow.is_file())
        if left_out and in_ci:
            self.record(command, tree, close_proof.DEFERRED)
            return close_proof.command_status(self.repo, self.plan, command, tree)
        if left_out:
            reason = "the suites-on-GitHub setting keeps it from running on this machine"
            return self.record(command, tree, close_proof.CANNOT_RUN, reason)

        saved = self.saved_failure(status)
        if saved:
            return self.judge(command, tree, saved)
        return self.run_command(command, tree)

    def executed(self, command):
        """The command as it runs: a shared run has to name its tests."""
        if command not in self.shared_runs.values():
            return command
        return command_targets.with_django_verbosity(command, self.repo)

    def saved_failure(self, status):
        """The log of a finished run that only its comparison with the base can still change, else None."""
        row = status.row
        if not row or not row.get("log") or not pathlib.Path(row["log"]).is_file():
            return None
        if status.verdict == close_proof.UNJUDGED or row.get("rejudge"):
            return pathlib.Path(row["log"])
        same_environment = row.get("env_digest") == self.env_digest
        if status.verdict == close_proof.FAILED and same_environment:
            return pathlib.Path(row["log"])
        return None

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
        # Unbuffered, so migration output cannot glue onto a test's line. The stored digest stays that of self.env.
        env = {**self.env, "PYTHONUNBUFFERED": "1"} if command in self.shared_runs.values() else self.env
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
        if status == 0:
            return self.record(command, tree, close_proof.PASSED, _edit_warning(changes), log)
        print(tail)
        if status == 2:
            return self.record(command, tree, close_proof.CANNOT_RUN, result, log)
        if details["exit_code"] == 0:
            return self.record(command, tree, close_proof.NOT_COMPARABLE, result, log)
        self.record(command, tree, close_proof.UNJUDGED, result, log)
        return self.judge(command, tree, log)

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

    def judge(self, command, tree, log):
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
            as_base = self.tests_failing_as_on_base(executed, output)
            if as_base:
                verdict, reason, rejudge = close_proof.FAILED_AS_BASE, as_base, False
            elif no_result:
                raise no_result

        leak = self.checkout_leak(command) if verdict in close_proof.GREEN else ""
        if leak:
            reason = f"`{command}` could not be compared with the base: {leak} imports the checkout's code"
            return self.record(command, tree, close_proof.NOT_COMPARABLE, reason, log)
        return self.record(command, tree, verdict, reason, log, rejudge=rejudge)

    def tests_failing_as_on_base(self, command, output):
        """The failed tests when the whole command fails the same way on the base, else ""."""
        try:
            judgment = full_check_targeted.judge_against_base(
                self.repo, command, output, self.base, self.timeout, self.env, full_check.run
            )
        except full_check_targeted.BaseRunNoResultError as error:
            raise NoResultError(str(error)) from error
        if judgment and judgment.excused:
            return "; ".join(judgment.entry["tests"])
        return ""

    def timeout_reason(self):
        return f"it did not finish within {self.timeout} s; run again with a longer --timeout"

    def checkout_leak(self, command):
        """What would make the base run the checkout's code, or "": an absolute PYTHONPATH entry, or an editable
        install in the linked environment folders or in the environment of a program the command starts."""
        for entry in self.env.get("PYTHONPATH", "").split(os.pathsep):
            # A relative entry resolves in the worktree.
            if os.path.isabs(entry) and pathlib.Path(entry).resolve().is_relative_to(self.repo):
                return f"the PYTHONPATH entry {entry}"
        folder = pathlib.Path(coder_gate_commands.command_directory(command, str(self.repo)))
        environments = [
            self.repo / entry
            for entry in [*_ignored_folders(self.repo), *_named_links(self.repo, command)]
            if pathlib.PurePosixPath(entry).name in ENVIRONMENT_FOLDERS
        ]
        for words in check_scope.step_words_after_wrappers(command):
            program = words[0] if words else ""
            found = str(folder / program) if "/" in program else shutil.which(program, path=self.env.get("PATH"))
            if found:
                # Not resolved: a virtual environment's python is a link to the system one.
                environments.append(pathlib.Path(found).parent.parent)
        return editable_installs.checkout_import(self.repo, environments)

    def compare_failed_tests(self, command, output):
        """(verdict, reason) after running only the failed tests on the final tree and on the base, side by side."""
        not_compared = f"`{command}` could not be compared with the base"
        folders = _ignored_folders(self.repo)
        left_out = [folder for folder in folders if pathlib.PurePosixPath(folder).name in ENVIRONMENT_FOLDERS]
        original = check_output.failure_blocks(self.repo, output, left_out)
        selectors = failed_test_rerun.failed_tests(command, output, self.repo)
        if not original or not selectors:
            return close_proof.NOT_COMPARABLE, f"{not_compared}: its failed tests cannot be named"
        narrowed = command_targets.replace_targets(command, self.repo, selectors)
        if narrowed is None or str(self.repo) in narrowed:
            return close_proof.NOT_COMPARABLE, f"{not_compared}: its failed tests cannot be run alone"

        print(f"close run: rerunning only the failed tests: `{narrowed}`", flush=True)
        with _comparison_worktrees(self.repo, self.base, command, folders) as worktrees:
            sides = [self.failures_in(worktree, narrowed, left_out) for worktree in worktrees]
        if None in sides:
            return close_proof.NOT_COMPARABLE, f"{not_compared}: the rerun's output cannot be read test by test"

        branch, base = sides
        differing = sorted(
            title
            for title in {*original, *branch, *base}
            if branch.get(title) != base.get(title) or branch.get(title) not in (None, original.get(title))
        )
        if differing:
            return close_proof.FAILED, "differs from the base: " + "; ".join(differing)
        return close_proof.SETTLED, "; ".join(sorted(original))

    def failures_in(self, worktree, command, left_out):
        """The failure blocks of one run in `worktree`, {} when it passed, None when they cannot be read."""
        log = worktree.parent / f"{worktree.name}.log"
        result, _tail, _details = full_check.run(
            worktree, command, str(log), self.timeout, env=self.env, base=self.base, targeted=True
        )
        status = full_check_targeted.targeted_exit(result)
        if result == full_check_base.NOT_RUN_TIMEOUT:
            raise TimeoutError(result)
        if status == full_check_targeted.NO_RESULT_EXIT:
            raise NoResultError(result)
        if status == 0:
            return {}
        # A message can hold the worktree's own path; both sides must read as the checkout.
        output = log.read_text(errors="replace").replace(str(worktree), str(self.repo))
        return check_output.failure_blocks(self.repo, output, left_out)


def _edit_warning(changes):
    if not changes.changed:
        return ""
    changed = ", ".join(sorted(changes.changed))
    return f"may include an edit made during the run; it left these changed: {changed}"


def _is_lint_or_type_check(command):
    if lint_commands.covers_python_lint(command):
        return True
    steps = [words for words in check_scope.step_words_after_wrappers(command) if words and words[0] != "cd"]
    return bool(steps) and all(_is_lint_step(words) for words in steps)


def _is_lint_step(words):
    words = check_scope.launched_runner(words)
    if "-m" in words:
        words = words[words.index("-m") + 1 :]
    if not words:
        return False
    words = [pathlib.PurePath(words[0]).name, *words[1:]]
    if suites_on_github.words_after_start(words, suites_on_github.LINT_PROGRAMS) is not None:
        return True
    script = words[2:3] if words[1:2] == ["run"] else words[1:2]
    return words[0] in SCRIPT_RUNNERS and bool(script) and script[0] in LINT_SCRIPT_WORDS


def _copy_failure(error):
    """The paths a failed copy names; shutil.Error carries (source, target, why) for each."""
    if isinstance(error, shutil.Error):
        return "; ".join(f"{source}: {why}" for source, _target, why in error.args[0][:3])
    return str(error)


def _listed_paths(repo, *arguments):
    finished = script_utils.run_git(repo, "ls-files", "-z", "--others", "--exclude-standard", *arguments)
    if finished.returncode != 0:
        raise CloseStopError(f"git ls-files failed in {repo}: {finished.stderr.strip()}")
    return [entry.rstrip("/") for entry in finished.stdout.split("\0") if entry]


def _ignored_folders(repo):
    entries = _listed_paths(repo, "--ignored", "--directory")
    return [entry for entry in entries if (repo / entry).is_dir() and pathlib.PurePosixPath(entry).name != CACHE_FOLDER]


def _named_links(repo, command):
    """The untracked symlinks a word of the command names or goes through."""
    words = [word for step in check_scope.step_words_after_wrappers(command) for word in step]
    links = [entry for entry in _listed_paths(repo) if (repo / entry).is_symlink()]
    return [link for link in links if any(word == link or word.startswith(f"{link}/") for word in words)]


def _fill_worktree(repo, worktree, folders, links):
    for entry in [*folders, *links]:
        source = repo / entry
        target = worktree / entry
        if target.exists() or target.is_symlink():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        if entry in links or source.name in ENVIRONMENT_FOLDERS:
            target.symlink_to(source.resolve())
            continue
        # Links are followed, so a test cannot write into the checkout through a copied one.
        shutil.copytree(source, target, ignore=shutil.ignore_patterns(CACHE_FOLDER), ignore_dangling_symlinks=True)


@contextlib.contextmanager
def _comparison_worktrees(repo, base, command, folders):
    """A detached worktree of the final tree, uncommitted work included, and one of the base."""
    folder = script_utils.required_git_path(repo, WORKTREE_FOLDER_GIT_PATH)
    folder.mkdir(parents=True, exist_ok=True)
    base_failure_run.sweep_leftovers(repo, folder)
    links = _named_links(repo, command)
    snapshot = worktree_snapshot.save_snapshot(repo, SNAPSHOT_REF)
    worktrees = []
    try:
        for commit in (snapshot, base):
            worktree = folder.resolve() / uuid.uuid4().hex
            added = script_utils.run_git(repo, "worktree", "add", "--detach", str(worktree), commit)
            if added.returncode != 0:
                raise CloseStopError(f"no comparison worktree was made: {added.stderr.strip()}")
            worktrees.append(worktree)
            _fill_worktree(repo, worktree, folders, links)
        yield worktrees
    finally:
        for worktree in worktrees:
            base_failure_run.remove_worktree(repo, worktree)
        script_utils.run_git(repo, "update-ref", "-d", SNAPSHOT_REF)


def _print_uncounted(commands):
    for command in dict.fromkeys(commands):
        if not _is_lint_or_type_check(command):
            print(f"not counted as a test command, not run here: `{command}`")


def run_owed_commands(repo, plan, base, timeout):
    """The worker's run of every owed command."""
    commands = close_proof.plan_commands(repo, plan)
    if not commands.owed and not commands.blocked:
        print("close run: no plan test command is owed")
    for command in commands.owed:
        print(f"owed: `{command}`")
    for command in commands.moved:
        print(f"not owed, its phase moved: `{command}`")
    for item in commands.not_owed:
        print(f"not owed, {item}")
    _print_uncounted(commands.uncounted)
    for line in commands.blocked:
        print(f"close run: {line}")

    code = EXIT_FAILED if commands.blocked else EXIT_GREEN
    if not commands.owed:
        return code

    close_run = CloseRun(repo, plan, base, timeout)
    step_changes.name_left_backups(repo)
    return _settle_owed(close_run, commands.owed, code)


def _settle_owed(close_run, owed, code):
    waiting = []
    without_result = {}
    for command in owed:
        run = close_run.shared_runs.get(command, command)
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
            waiting.append(command)
            continue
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
            return run_owed_commands(repo, plan, base, args.timeout)
    except process_group.StopRequested:
        print("close run: stopped by a signal")
        return EXIT_NO_RESULT


def start_or_join(repo, argv):
    """Start the detached worker, or join the live one, and wait for it."""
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
    commands = close_proof.plan_commands(repo, plan)
    if commands.owed:
        tree = close_proof.work_tree_id(repo)
        for command in commands.owed:
            status = close_proof.command_status(repo, plan, command, tree)
            print(close_proof.status_line(command, status))
    problem = close_proof.problem(repo, plan)
    if problem:
        print(problem)
        return EXIT_FAILED
    if not commands.owed:
        print("close run: no plan test command is owed")
    return EXIT_GREEN


def record_answer(repo, plan, args):
    owed = close_proof.plan_commands(repo, plan).owed
    if args.command not in [*owed, *command_cover.shared_runs(owed, repo).values()]:
        raise CloseStopError(f"the plan owes no command `{args.command}`")
    tree = close_proof.work_tree_id(repo)
    status = close_proof.command_status(repo, plan, args.command, tree)
    # An unfinished CI run takes an answer too, though nothing asks for one.
    if status.verdict not in (*close_proof.ANSWERABLE, close_proof.CI_PENDING):
        allowed = " or ".join(close_proof.ANSWERABLE)
        raise CloseStopError(f"only a command that is {allowed} takes an answer; {args.command!r} is {status.verdict}")
    if not args.reason.strip() or not args.by.strip():
        raise CloseStopError("an answer needs a reason and who gave it")
    close_proof.append_close_row(repo, close_proof.ANSWER_ROW, args.command, tree, reason=args.reason, by=args.by)
    print(f"{close_proof.ANSWERED}: `{args.command}` ({args.by}: {args.reason})")
    return EXIT_GREEN


def command_arguments(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    verbs = parser.add_subparsers(dest="verb", required=True)
    for verb in ("run", "problem", "answer"):
        sub = verbs.add_parser(verb)
        sub.add_argument("repo")
        named = sub.add_mutually_exclusive_group(required=True)
        named.add_argument("--plan")
        named.add_argument("--no-plan", action="store_true")
        if verb == "run":
            sub.add_argument("--base", required=True)
            sub.add_argument("--timeout", type=int, default=DEFAULT_COMMAND_TIMEOUT)
            sub.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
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

    base = script_utils.git_output(repo, "rev-parse", "--verify", "--end-of-options", f"{args.base}^{{commit}}")
    if not base:
        raise CloseStopError(f"--base names no commit: {args.base}")
    if args.worker:
        return run_worker(args, repo, plan, base)
    return start_or_join(repo, argv)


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
