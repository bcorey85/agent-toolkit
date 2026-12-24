#!/usr/bin/env python3
"""Run the plan's commands, record what happened, and take a verdict per item on what was recorded.

    close_commands.py run <repo> --base <rev> [--plan <path>] [--item <n>]... [--command <text>]... [--again]
                                 [--on-base] [--timeout SECONDS]
    close_commands.py show <repo> --plan <path> [--base <rev>]
    close_commands.py verdict <repo> --plan <path> --item <n> (--pass | --fail) --line <log line> [--reason <text>]
                                 [--run-of <item number or command>] [--base-line <line> | --accepted-by <who>]
                                 [--base <rev>]
    close_commands.py verdict <repo> --plan <path> --item <n> --no-command --reason <text>

`run` works detached and waits up to 540 s, then exits 4; the same call joins the live run, or prints the run that
ended since. Exit 0 when every command it names has a record with exit 0; 1 when one does not or the call cannot go
on; 3 when a command ended with no record or a stop signal ended the run. `show` exits 1 while lib/close_proof.py
`problem` finds something."""

import argparse
import json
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
import comparison_guards
import file_lock
import full_check
import full_check_base
import full_check_receipt
import gate_commands
import gate_env
import github_run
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

WAIT_SECONDS = 540
DEFAULT_COMMAND_TIMEOUT = 3600
EXIT_GREEN, EXIT_FAILED, EXIT_NO_RESULT, EXIT_STILL_RUNNING = 0, 1, 3, 4
KEPT_OFF_LINE = "close run: not run on this machine: the suites-on-GitHub setting keeps it off\n"


class CloseStopError(Exception):
    """The call cannot go on."""


class NoResultError(Exception):
    """A command did not finish a run, so it gets no `ended` row."""


class Ran(NamedTuple):
    """How one run ended. `exit_code` is None for a timeout and for a command that was not run."""

    exit_code: int | None
    timed_out: bool = False
    note: str = ""
    env: dict | None = None  # A receipt's own; None for a run of this call.


class Recorder:
    def __init__(self, repo, plan, base, timeout):
        self.repo = repo
        self.plan = plan
        self.base = base
        self.timeout = timeout
        self.env = close_proof.check_env(repo, plan)
        self.log_folder = script_utils.required_git_path(repo, LOG_FOLDER_GIT_PATH)
        self.log_folder.mkdir(parents=True, exist_ok=True)

    def record(self, command, place, again):
        """Run `command` in `place` and store its started and ended rows."""
        ignored = None  # The IgnoredCopy a base run gets; None for a run in the checkout.
        if place == close_proof.BASE:
            refusal = comparison_guards.checkout_problem(self.repo, command, self.env)
            if refusal:
                raise NoResultError(f"not run on the base: {refusal}")
            # Before the started row, which would void an older base record.
            ignored = self.survey_for_base(command)
        tree = close_proof.work_tree_id(self.repo)
        run_id = uuid.uuid4().hex
        log = self.log_folder / f"{run_id}.log"
        row = {"run_id": run_id, "command": command, "place": place, "tree": tree, "base": self.base, "log": str(log)}
        close_proof.append_record(self.repo, close_proof.STARTED, **row)
        print(f"close run: running `{command}`", flush=True)

        ran = self.run(command, tree, log, again, ignored)
        _name_silence(log, ran)
        env = ran.env or gate_env.comparable_env_hashes(command, self.env)
        ended = {"run_id": run_id, "exit": ran.exit_code, "timed_out": ran.timed_out, "note": ran.note, "env": env}
        close_proof.append_record(self.repo, close_proof.ENDED, **ended)

    def run(self, command, tree, log, again, ignored):
        if self.kept_off(command):
            script_utils.write_text_atomically(log, KEPT_OFF_LINE)
            return Ran(None)
        if ignored is not None:
            return self.run_on_base(command, log, ignored)
        receipt = None if again else _passed_full_check(self.repo, command, self.env)
        if receipt:
            source, exit_code, env = receipt
            shutil.copyfile(source, log)
            return Ran(exit_code, note=f"taken from the full-check receipt, log {source}", env=env)
        return self.run_in_checkout(command, tree, log)

    def kept_off(self, command):
        """Whether the suites-on-GitHub setting keeps this test command off this machine."""
        if not gate_commands.is_test_command(command, self.repo):
            return False
        setting = suites_on_github.read_setting(suites_on_github.DEFAULT_SOURCE)
        workflow = self.repo / github_run.WORKFLOW_DIR / github_run.workflow_for(self.repo)
        in_ci = full_check_base.full_suite_runs_in_ci(self.repo)
        return suites_on_github.skips_check(setting, in_ci, command, self.repo, workflow.is_file())

    def survey_for_base(self, command):
        try:
            linked = base_environment.env_dirs(self.repo, command)
            return base_environment.survey_ignored(self.repo, linked)
        except OSError as error:
            raise NoResultError(f"not run on the base: an ignored file cannot be read: {error}") from error

    def run_on_base(self, command, log, ignored):
        repo = self.repo
        note = comparison_guards.failure_comparison_problem(repo, self.base, command, self.env)
        if ignored.refusal:
            note = "; ".join(filter(None, [note, ignored.refusal]))

        def fill(worktree):
            links = base_environment.named_links(repo, command)
            base_environment.fill_worktree(repo, worktree, ignored, links)

        fill_base = None if ignored.refusal else fill
        ran = base_failure_run.run_as_written(
            repo, self.base, command, self.env, self.timeout, full_check.run, fill_base
        )
        timed_out = ran.result == full_check_base.NOT_RUN_TIMEOUT
        if not ran.result or (ran.result in full_check_base.NO_RESULT_RESULTS and not timed_out):
            raise NoResultError(f"no base run: {ran.report.problem}")
        if note:
            print(f"close run: note on the base run: {note}")
        script_utils.write_text_atomically(log, ran.output)
        exit_code = None if timed_out else ran.details["exit_code"]
        return Ran(exit_code, timed_out, note)

    def run_in_checkout(self, command, tree, log):
        repo = self.repo
        run_id = log.stem
        head = script_utils.head_commit(repo)
        backup_dir = step_changes.backup_folder(repo) / f"close-{run_id}"
        dirty_files = step_changes.save_dirty_files(repo, log, backup_dir)
        before = worktree_snapshot.take(repo)
        groups = []
        note = ""
        try:
            exit_code = full_check.run_check_command(repo, command, str(log), self.timeout, self.env, groups.append)
            changes = self.changes_since(before)
            with process_group.stop_requests.held():
                if changes.paths:
                    note = _edit_note(changes)
                    self.undo_changes(command, run_id, changes, dirty_files)
                step_changes.settle_backup(dirty_files)
        except process_group.StopRequested:
            self.undo_after_stop(command, run_id, before, groups, dirty_files)
            raise
        if script_utils.head_commit(repo) != head or close_proof.work_tree_id(repo) != tree:
            raise CloseStopError(f"`{command}` changed the checked tree or HEAD")

        if exit_code is None:
            return Ran(None, timed_out=True, note=note)
        if process_group.is_stop_exit(exit_code):
            note = "; ".join(filter(None, ["a stop signal killed the command", note]))
        return Ran(exit_code, note=note)

    def changes_since(self, before):
        kinds = zip(worktree_snapshot.CHANGE_KINDS, worktree_snapshot.changes_since(before), strict=True)
        return step_changes.left_by_step(self.repo, dict(kinds))

    def undo_after_stop(self, command, run_id, before, groups, dirty_files):
        """Put back what a stopped command changed. Only the first stop signal raises, so a later one cannot cut
        this short. A failure is printed, so the run still ends as stopped."""
        copies = f"your copies are under {step_changes.backup_folder(self.repo)} (close-{run_id}*)"
        if groups and not process_group.wait_until_group_gone(groups[-1], process_group.STOP_WAIT_SECONDS):
            print(f"close run: `{command}` still has processes running, nothing put back; {copies}")
            return
        changes = self.changes_since(before)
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


def _edit_note(changes):
    if not changes.changed:
        return ""
    changed = ", ".join(sorted(changes.changed))
    note = f"may include an edit made during the run; it left these changed: {changed}"
    print(f"close run: {note}")
    return note


def _name_silence(log, ran):
    """Give a command that printed nothing a line a verdict can cite."""
    if log.is_file() and log.read_bytes().strip():
        return
    ending = "timed out" if ran.timed_out else f"exit {ran.exit_code}"
    with log.open("a") as handle:
        handle.write(f"close run: no output, {ending}\n")


def _passed_full_check(repo, command, env):
    """(log, exit code, environment hashes) of the newest full check when it passed on this tree and ran all of this
    command in this environment, else None."""
    problem, finished = full_check_receipt.check_latest_receipt(repo)
    passed = (full_check_base.PASSED, full_check_base.CHECK_ONLY_PASSED, full_check_base.LINT_ONLY_PASSED)
    if problem or finished.get("result") not in passed:
        return None
    started, _rows = full_check_receipt.latest_run(repo)
    if started["run_id"] != finished["run_id"] or started.get("command") != command or started.get("left_out"):
        return None
    hashes = gate_env.comparable_env_hashes(command, env)
    log = pathlib.Path(finished.get("log") or "")
    if finished.get("env") != hashes or not log.is_file():
        return None
    return log, finished["exit"], hashes


def asked_item(items, number):
    item = next((item for item in items if item.number == number), None)
    if item is None:
        raise CloseStopError(f"the plan has no item {number}")
    if item.left_out:
        raise CloseStopError(f"item {number} is not asked for: {item.left_out}")
    return item


def asked_command(items, number):
    item = asked_item(items, number)
    if not item.command:
        raise CloseStopError(f"item {number}: {close_proof.unread_command_text(item)}")
    return item.command


def commands_to_run(repo, plan, base, args, place):
    """(commands, unsettled items with no command): the named items then the handed commands, or with neither every
    plan item that has no finished record and no verdict that counts. Each command is listed once."""
    items = close_proof.plan_items(repo, plan) if plan else []
    if args.item or args.command:
        named = [asked_command(items, number) for number in args.item]
        return list(dict.fromkeys([*named, *args.command])), []
    if not plan:
        raise CloseStopError("with no --plan, name the commands with --command")

    asked = [item for item in items if not item.left_out]
    records = close_proof.Records(repo, plan, base)
    unreadable = [item for item in asked if not item.command and close_proof.item_problem(records, item)]
    missing = [item.command for item in asked if item.command and (args.again or _owes_run(records, item, place))]
    return list(dict.fromkeys(missing)), unreadable


def _owes_run(records, item, place):
    if not close_proof.item_problem(records, item):
        return False
    return records.finished(item.command, place) is None


def record_commands(args, repo, plan, base):
    """The worker's run of `run`."""
    place = close_proof.BASE if args.on_base else close_proof.CHECKOUT
    commands, unreadable = commands_to_run(repo, plan, base, args, place)
    for item in unreadable:
        print(f"close run: item {item.number}: {close_proof.unread_command_text(item)}")
    if not commands:
        print("close run: nothing to run, `show` lists the results: no item owes a run on this code")
    code = EXIT_FAILED if unreadable else EXIT_GREEN

    recorder = Recorder(repo, plan, base, args.timeout)
    step_changes.name_left_backups(repo)
    for command in commands:
        try:
            if args.again or not close_proof.Records(repo, plan, base).finished(command, place):
                recorder.record(command, place, args.again)
        except NoResultError as error:
            print(f"close run: no result: `{command}` ({error})", flush=True)
            code = EXIT_NO_RESULT
            continue
        record = close_proof.Records(repo, plan, base).finished(command, place)
        if record is None:
            raise CloseStopError(f"the code changed while `{command}` ran")
        print(f"{_record_text(record)}: `{command}`", flush=True)
        if record.ended["exit"] != 0:
            code = code or EXIT_FAILED
    return code


def _record_text(record):
    return f"{record.outcome}, {record.seconds:.0f} s, run {record.run_id}, log {record.log}"


def run_worker(args, repo, plan, base):
    try:
        with process_group.stop_requests.raising():
            return record_commands(args, repo, plan, base)
    except process_group.StopRequested:
        print("close run: stopped by a signal")
        return EXIT_NO_RESULT


def start_or_join(repo, argv):
    """Start the detached worker, or join the one of this same call, and wait for it. A join is never refused: the
    live run may be changing the tree."""
    state_path = script_utils.required_git_path(repo, RUN_STATE_GIT_PATH)
    output_path = script_utils.required_git_path(repo, RUN_OUTPUT_GIT_PATH)
    exit_path = script_utils.required_git_path(repo, RUN_EXIT_GIT_PATH)
    state_path.parent.mkdir(parents=True, exist_ok=True)
    with file_lock.hold_exclusive(script_utils.required_git_path(repo, RUN_LOCK_GIT_PATH), 30):
        state = json.loads(state_path.read_text()) if state_path.is_file() else None
        live = None
        if state:
            live = process_group.DetachedProcess(state["watcher_pid"], str(exit_path), state["command_pid"])
            if not live.has_ended() and state["argv"] != argv:
                raise CloseStopError(f"another close run is live: {' '.join(state['argv'])}")
            # An ended run whose output no call has read yet is printed, not started again.
            if live.has_ended() and (state["argv"] != argv or not state.get("unread")):
                live = None
        if live is None:
            with output_path.open("wb") as output:
                worker = [sys.executable, "-u", str(SCRIPT_PATH), *argv, "--worker"]
                live = process_group.start_detached(worker, str(repo), output.fileno(), output.fileno(), exit_path)
            state = {"argv": argv, "watcher_pid": live.watcher_pid, "command_pid": live.command_pid, "unread": False}
            script_utils.write_json_atomically(state_path, state)

    deadline = time.monotonic() + WAIT_SECONDS
    while not live.has_ended() and time.monotonic() < deadline:
        time.sleep(0.2)
    ended = live.has_ended()
    if state.get("unread") != (not ended):
        script_utils.write_json_atomically(state_path, {**state, "unread": not ended})
    print(output_path.read_text(errors="replace"), end="")
    if not ended:
        print("close run: still running; repeat the same command to join it")
        return EXIT_STILL_RUNNING
    code = process_group.detached_returncode(exit_path)
    return code if code in (EXIT_GREEN, EXIT_FAILED) else EXIT_NO_RESULT


def show(repo, plan, base):
    records = close_proof.Records(repo, plan, base)
    items = close_proof.plan_items(repo, plan)
    for item in items:
        print(f"item {item.number}: {item.text}")
        if item.left_out:
            print(f"  not asked for: {item.left_out}")
        else:
            _show_command(records, item)
            _show_verdict(records, item)
    _show_nonzero_passes(records, items)
    _show_no_command_items(records, items)
    problem = close_proof.problem(repo, plan, base)
    if problem:
        print(problem)
        return EXIT_FAILED
    return EXIT_GREEN


def _show_command(records, item):
    if not item.command:
        print(f"  its command cannot be read: {item.problem}")
        return
    print(f"  command: {item.command}")
    record = records.finished(item.command)
    if record is None:
        print("  no finished record on this code")
    else:
        _show_run("run", record)
    base = records.finished(item.command, close_proof.BASE)
    if base:
        _show_run("base run", base)


def _show_verdict(records, item):
    verdict = records.verdict(item)
    if verdict is None:
        print("  no verdict")
        return
    cited_line = f", cited line: {verdict['line']}" if verdict["line"] else ""
    print(f"  verdict: {verdict['verdict']}{cited_line}")
    cited = records.finished(verdict["run_of"]) if verdict["run_of"] else None
    if cited:
        _show_run(f"cited run of `{verdict['run_of']}`", cited)
    if verdict["base_line"]:
        print(f"  cited base line: {verdict['base_line']}")
    if verdict["accepted_by"]:
        when = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(verdict["at"]))
        print(f"  accepted by: {verdict['accepted_by']}, recorded {when}")
    refusal = close_proof.verdict_problem(records, item, verdict)
    if refusal:
        print(f"  does not count: {refusal}")
    if verdict["reason"]:
        exception = verdict["verdict"] == close_proof.FAIL and not refusal
        print(f"  {'EXCEPTION' if exception else 'reason'}: {verdict['reason']}")


def _show_nonzero_passes(records, items):
    """List, by run, each `pass` that counts on a nonzero exit. Such a pass can be real, so none is judged here."""
    runs = {}
    for item in items:
        if item.left_out:
            continue
        verdict = records.verdict(item)
        if verdict is None or verdict["verdict"] != close_proof.PASS:
            continue
        if close_proof.verdict_problem(records, item, verdict):
            continue
        command = close_proof.cited_command(item, verdict["run_of"])
        record = records.finished(command)
        if record.ended["exit"] != 0:
            _, passes = runs.setdefault(record.run_id, (record, []))
            passes.append((item, verdict))

    for record, passes in runs.values():
        command = record.started["command"]
        print(f"PASS ON A NONZERO EXIT: {record.outcome}: `{command}`, run {record.run_id}")
        for item, verdict in passes:
            cited = f"cited line: {verdict['line']}, reason: {verdict['reason']}"
            print(f"  item {item.number}: {item.text}, {cited}")


def _show_no_command_items(records, items):
    """List each item settled with a `--no-command` verdict that counts, for the recap. None is judged here."""
    for item in items:
        verdict = None if item.left_out else records.verdict(item)
        if verdict is None or verdict["verdict"] != close_proof.NO_COMMAND:
            continue
        if not close_proof.verdict_problem(records, item, verdict):
            print(f"SETTLED WITH NO COMMAND: item {item.number}: {item.text}, reason: {verdict['reason']}")


def _show_run(label, record):
    print(f"  {label}: {_record_text(record)}")
    if record.ended["note"]:
        print(f"  {label} note: {record.ended['note']}")


def take_verdict(repo, plan, args):
    """Store the verdict. A `pass` that does not count is refused; a `fail` is stored either way, so that no earlier
    pass outlives it."""
    items = close_proof.plan_items(repo, plan)
    item = asked_item(items, args.item)
    run_of = args.run_of
    if run_of.isdigit():
        run_of = asked_command(items, int(run_of))
    if run_of == item.command:
        run_of = ""
    passes = args.verdict == close_proof.PASS
    no_command = args.verdict == close_proof.NO_COMMAND
    if no_command and (args.line or run_of or args.base_line or args.accepted_by):
        raise CloseStopError("--no-command takes only --reason")
    if not no_command and not args.line:
        raise CloseStopError("--pass and --fail need --line")
    if passes and (args.base_line or args.accepted_by):
        raise CloseStopError("--base-line and --accepted-by go with --fail")
    if run_of and not passes and item.command:
        raise CloseStopError("--run-of goes with --pass when the item names its own command")

    records = close_proof.Records(repo, plan, args.base)
    command = close_proof.cited_command(item, run_of)
    record = records.finished(command)
    base = records.finished(command, close_proof.BASE) if args.base_line else None
    row = {"item": item.text, "run_id": record.run_id if record else "", "run_of": run_of}
    row |= {"verdict": args.verdict, "line": args.line, "reason": args.reason.strip()}
    row |= {"accepted_by": args.accepted_by.strip(), "base_line": args.base_line}
    row |= {"base_run_id": base.run_id if base else "", "tree": records.tree}
    refusal = close_proof.verdict_problem(records, item, row)
    if refusal and (passes or no_command):
        raise CloseStopError(f"item {item.number}: {refusal}")

    close_proof.append_record(repo, close_proof.VERDICT, **row)
    print(f"verdict recorded: item {item.number} {args.verdict}")
    if refusal:
        print(f"close run: item {item.number} stays open: {refusal}")
        return EXIT_FAILED
    return EXIT_GREEN


def command_arguments(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    verbs = parser.add_subparsers(dest="verb", required=True)
    run = verbs.add_parser("run")
    run.add_argument("repo")
    run.add_argument("--plan")
    run.add_argument("--base", required=True)
    run.add_argument("--item", type=int, action="append", default=[])
    run.add_argument("--command", action="append", default=[])
    run.add_argument("--again", action="store_true", help="run a command that already has a record")
    run.add_argument("--on-base", action="store_true", help="run on a copy of the base commit")
    run.add_argument("--timeout", type=int, default=DEFAULT_COMMAND_TIMEOUT)
    run.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    shown = verbs.add_parser("show")
    shown.add_argument("repo")
    shown.add_argument("--plan", required=True)
    verdict = verbs.add_parser("verdict")
    verdict.add_argument("repo")
    verdict.add_argument("--plan", required=True)
    for read in (shown, verdict):
        read.add_argument("--base", help="the close's base, for a verdict that cites a base run")
    verdict.add_argument("--item", type=int, required=True)
    result = verdict.add_mutually_exclusive_group(required=True)
    result.add_argument("--pass", dest="verdict", action="store_const", const=close_proof.PASS)
    result.add_argument("--fail", dest="verdict", action="store_const", const=close_proof.FAIL)
    result.add_argument(
        "--no-command",
        dest="verdict",
        action="store_const",
        const=close_proof.NO_COMMAND,
        help="no command applies to an item whose command cannot be read; --reason says why",
    )
    verdict.add_argument("--line", default="", help="the log line that shows it, for --pass and --fail")
    verdict.add_argument("--reason", default="")
    verdict.add_argument("--run-of", default="", help="an item number or the exact text of a command that ran")
    way_out = verdict.add_mutually_exclusive_group()
    way_out.add_argument("--base-line", default="")
    way_out.add_argument("--accepted-by", default="", help="who accepted the failure, only after the user said so")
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
    if args.verb == "show":
        return show(repo, plan, args.base)
    if args.verb == "verdict":
        return take_verdict(repo, plan, args)

    base = close_proof.named_base_commit(repo, args.base, required=True)
    if args.worker:
        return run_worker(args, repo, plan, base)
    return start_or_join(repo, argv)


def main(argv):
    args = command_arguments(argv)
    try:
        return run_verb(args, [word for word in argv if word != "--worker"])
    except (
        CloseStopError,
        close_proof.RecordError,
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
