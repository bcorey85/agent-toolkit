#!/usr/bin/env python3
"""Wait, inside the code-fork, for a background subagent or for the targeted check.

    python3 ~/.claude/scripts/code/code_wait.py agent <agent id>
    code_wait.py check <repo> [--restart] -- --base <rev> --log <path> [--plan <path> --phase <id>] [--timeout <s>]
    code_wait.py check <repo>

A nested Agent call in a code-fork that returns only an agent id (a background dispatch) has no report yet, and a
code-fork that ends its turn hands back, so the code-fork waits here instead.
`agent` waits for the subagent's transcript to finish and prints its hand-back report, only a report no earlier wait
printed: a resumed agent's old report is not printed again.
Each call waits at most WAIT_SECONDS, then says to run the same command again.
`check` with flags starts `full_check.py <repo> --targeted` outside this call's process tree, so the harness's kill of
a stopped Bash call does not reach it, with its output in `check-run.out` in the run folder (`<git dir>/code-phase`),
and waits. It prints the check's output and exits with its code, or 3 when the check left none; while the check still
runs it exits 4 and names the bare call. A second flagged call of the same base, plan and phase joins the running check,
unless HEAD or a file that existed at its start moved (or `--restart` is given): then it stops that check and starts
again. Another base, plan or phase is refused.
After a coder's report it prints one more line group: `PLAN-IMPACT-RECORDS: <json>` when the report's plan impact
reads, `PLAN-IMPACT-REFUSED:` with the fixed form and a SendMessage step when it does not and the coder was not asked
before, and `PLAN-IMPACT-STOP:` when it still does not after the coder was asked once.
"""

import argparse
import datetime
import json
import os
import pathlib
import re
import shlex
import sys
import time

SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(SCRIPTS_DIR / "lib"), str(SCRIPTS_DIR / "review")]
import code_run_names
import full_check_receipt
import loop_transcript
import plan_impact
import process_group
import script_utils
import session_registry
import waited_check
from code_run_folder import phase_dir
from code_run_names import NO_REPORT, STILL_WORKING
from full_check_base import NO_RESULT_EXIT
from harness_limits import BACKGROUND_AFTER_SECONDS

# Stay under both the harness's BACKGROUND_AFTER_SECONDS (180 s) and a subagent's Bash tool timeout
# (120 s default; forks commonly pass 110-115 s) so the wait returns in the foreground instead of being
# moved to the background.
WAIT_SECONDS = min(BACKGROUND_AFTER_SECONDS - 30, 90)
POLL_SECONDS = 5
# How long a finished agent's empty report is re-read before it counts as no report.
SETTLE_SECONDS = 3
SETTLE_POLL_SECONDS = 0.25
# How long a command that looks ended is given for its watcher to write the exit record.
EXIT_RECORD_WAIT_SECONDS = 2
EXIT_RECORD_POLL_SECONDS = 0.05
PLAN_IMPACT_REFUSED = "PLAN-IMPACT-REFUSED:"
PLAN_IMPACT_STOP = "PLAN-IMPACT-STOP:"
PLAN_IMPACT_ASKED_KEY = "plan_impact_asked"
AGENT_ID = re.compile(r"a[0-9a-f]{16}")
AGENT_ID_FORM = "the agentId an Agent call returned: `a` and 16 hex digits"
# One JSON file per agent id: the report line an agent wait printed last. Agent ids are global and the fork's cwd is
# not fixed, so the record sits outside any repo.
AGENT_REPORTS_DIR = pathlib.Path.home() / ".claude" / "state" / "agent-reports"
PID_FILE = "pid"
FULL_CHECK = SCRIPTS_DIR / "review" / code_run_names.FULL_CHECK_SCRIPT
# How long a check that is stopped for a restart is given to kill its suite and put deleted files back.
STOP_CHECK_SECONDS = 30


class UsageError(Exception):
    pass


def agent_transcript(agent_id):
    # The newest transcript of this agent id under any session's subagents folder, or None before it is written.
    transcript_name = script_utils.subagent_transcript_name(agent_id)
    transcripts = list(session_registry.projects_dir().glob(f"*/*/subagents/{transcript_name}"))
    if not transcripts:
        return None
    return max(transcripts, key=lambda transcript: transcript.stat().st_mtime)


def finished_transcript(agent_id):
    """The agent's transcript once it has finished, else None."""
    transcript = agent_transcript(agent_id)
    if transcript is None or not loop_transcript.agent_finished(transcript):
        return None
    return transcript


def settled_agent_read(transcript):
    """The LoopTranscript of a finished agent's transcript.
    The harness marks the agent finished before its last transcript line (the hand-back's result) is on disk, so a
    read with a hand-back call and no result yet, or with no report, is retried for SETTLE_SECONDS."""
    reads = []

    def settled_read():
        read = loop_transcript.LoopTranscript(transcript)
        reads.append(read)
        return not read.handback_pending and bool(report_of(read).strip())

    script_utils.wait_for(settled_read, SETTLE_SECONDS, SETTLE_POLL_SECONDS)
    return reads[-1]


def is_coder_transcript(transcript):
    agent_type = loop_transcript.agent_meta(transcript).get("agentType")
    return isinstance(agent_type, str) and bool(script_utils.CODERS.match(agent_type))


def plan_impact_lines(agent_id, transcript, report, asked):
    """(the lines to print after a coder's report, whether the coder has now been asked for its plan impact)."""
    try:
        records = plan_impact.read(report)
    except plan_impact.PlanImpactFormatError as error:
        if asked:
            stop = (
                f"{PLAN_IMPACT_STOP} coder {agent_id} was asked once and its report still holds no plan impact "
                f"in the fixed form ({error}). Report: {transcript}. No plan impact was recorded. STOP with "
                f"this line and dispatch no coder on it."
            )
            return [stop], True
        refusal = f"{PLAN_IMPACT_REFUSED} {error}"
        wait_command = f"python3 {pathlib.Path(__file__).resolve()} agent {agent_id}"
        send = (
            f"SendMessage agent {agent_id} the lines above, from `{PLAN_IMPACT_REFUSED}` on, and ask for its "
            f"plan impact in that form; then run `{wait_command}` again."
        )
        return [refusal, *plan_impact.FIXED_FORM.splitlines(), plan_impact.FIXED_FORM_RULE, send], True
    return [plan_impact.records_line(records)], False


def report_of(read):
    """The message of the last hand-back call a hook did not block, else the last text, else ''."""
    return read.handback_message or read.last_text or ""


def report_line(read):
    """The transcript line of the report `report_of` returns, -1 when the transcript holds none."""
    if read.handback_message:
        return read.handback_lines[-1]
    if read.last_text_line is None:
        return -1
    return read.last_text_line


def printed_report_file(agent_id):
    return script_utils.state_file_path(AGENT_REPORTS_DIR, agent_id, ".json")


def printed_report(agent_id):
    """{"agent_id", "line", "time", "plan_impact_asked"} of the report an earlier wait printed for this agent,
    {} when none.

    A record with no `plan_impact_asked` reads as False."""
    record_file = printed_report_file(agent_id)
    if not record_file.is_file():
        return {}
    try:
        record = json.loads(record_file.read_text())
        record["line"] = int(record["line"])
        record["time"] = str(record["time"])
        record[PLAN_IMPACT_ASKED_KEY] = bool(record.get(PLAN_IMPACT_ASKED_KEY, False))
    except (ValueError, KeyError, TypeError) as error:
        sys.exit(
            f'code_wait: {record_file} is not the {{"agent_id", "line", "time", '
            f'"plan_impact_asked"}} JSON object this wait writes ({error!r}); delete it and run this wait again'
        )
    return record


def record_printed_report(agent_id, line, plan_impact_asked=False):
    record_file = printed_report_file(agent_id)
    record_file.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "agent_id": agent_id,
        "line": line,
        "time": datetime.datetime.now().isoformat(timespec="seconds"),
        PLAN_IMPACT_ASKED_KEY: plan_impact_asked,
    }
    script_utils.write_text_atomically(record_file, json.dumps(record) + "\n")


def checked_agent_id(word):
    if not AGENT_ID.fullmatch(word):
        raise UsageError(f"{word!r} is not an agent id; expected {AGENT_ID_FORM}, as its own argument")
    return word


def running_review_pid(repo):
    """The pid in <git dir>/code-phase/pid when that process is alive, else None."""
    pid_file = phase_dir(repo) / PID_FILE
    try:
        pid = int(pid_file.read_text().strip())
    except (OSError, ValueError):
        return None
    return pid if process_group.pid_is_alive(pid) else None


def start_in_background(argv, cwd, output_file, error_file, exit_file):
    """Start argv where a kill of this Bash call's process tree does not reach it, so it outlives the call. The two
    files may be one."""
    # The command's output streams, not state writes: each file starts empty and fills while the command runs.
    streams = {name: os.open(name, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644) for name in {output_file, error_file}}
    try:
        return process_group.start_detached(argv, cwd, streams[output_file], streams[error_file], exit_file)
    except process_group.DetachedStartError as error:
        raise UsageError(f"{error}; its traceback is in {error_file}") from error
    finally:
        for stream in streams.values():
            os.close(stream)


def recorded_returncode(exit_file):
    """The exit code the watcher wrote, None when it wrote none."""
    script_utils.wait_for(exit_file.exists, EXIT_RECORD_WAIT_SECONDS, EXIT_RECORD_POLL_SECONDS)
    return process_group.detached_returncode(exit_file)


def end_text(returncode, exit_file):
    if returncode is None:
        return f"ended with no exit record in {exit_file}"
    return process_group.returncode_text(returncode)


def code_wait_command(*words):
    return shlex.join(["python3", str(pathlib.Path(__file__).resolve()), *words])


def print_run_again(verb, repo):
    print(f"Still working. Run `{code_wait_command(verb, repo)}` again.")


class CheckFlagsParser(argparse.ArgumentParser):
    def error(self, message):
        raise UsageError(f"check flags: {message}")


def check_flags(words):
    parser = CheckFlagsParser(add_help=False, allow_abbrev=False)
    parser.add_argument("--base", required=True)
    parser.add_argument("--log", required=True)
    parser.add_argument("--plan")
    parser.add_argument("--phase")
    parser.add_argument("--timeout")
    flags, extra = parser.parse_known_args(words)
    if extra:
        raise UsageError(f"{' '.join(extra)}: this script adds the repo and --targeted itself; leave them out")
    return flags


def check_is_live(folder, run):
    try:
        return waited_check.is_live(folder, run)
    except process_group.ProcessQueryError as error:
        print(f"code_wait: {error}", file=sys.stderr)
        raise SystemExit(NO_RESULT_EXIT) from error


def check_has_ended(folder, run, seconds):
    return script_utils.wait_for(lambda: not check_is_live(folder, run), seconds, POLL_SECONDS)


def print_check_output(folder):
    output = (folder / waited_check.OUTPUT_FILE).read_text(encoding="utf-8", errors="replace")
    sys.stdout.write(output)


def start_check(repo, folder, base, plan, log, flags):
    folder.mkdir(parents=True, exist_ok=True)
    head, snapshot = waited_check.start_state(repo)
    argv = [sys.executable, str(FULL_CHECK), repo, code_run_names.TARGETED_FLAG, "--base", base, "--log", log]
    for flag, value in (("--plan", plan), ("--phase", flags.phase), ("--timeout", flags.timeout)):
        if value is not None:
            argv += [flag, value]
    output_file = folder / waited_check.OUTPUT_FILE
    process = start_in_background(argv, repo, output_file, output_file, folder / waited_check.EXIT_FILE)
    run = waited_check.CheckRun(
        watcher_pid=process.watcher_pid,
        check_pid=process.command_pid,
        base=base,
        plan=plan,
        phase=flags.phase,
        head=head,
        snapshot=snapshot,
        log=log,
        started_at=datetime.datetime.now().isoformat(timespec="seconds"),
    )
    waited_check.record_run(folder, run)
    return run


def stop_check(folder, run):
    """Whether the running check ended after a SIGTERM; its output is printed when it did."""
    if run.check_pid is not None:
        process_group.terminate_group(run.check_pid)
    if not check_has_ended(folder, run, STOP_CHECK_SECONDS):
        print(f"The running check (pid {run.check_pid}) did not end after SIGTERM: nothing was started.")
        return False
    print("The running check was stopped. Its output:")
    print_check_output(folder)
    return True


def print_join(repo, words, moves):
    print(code_run_names.CHECK_JOINED_LINE)
    if not moves.missing and not moves.new:
        return
    if moves.missing:
        print(f"Missing since that check started: {', '.join(moves.missing)}")
    if moves.new:
        print(f"New since that check started: {', '.join(moves.new)}")
    restart = code_wait_command(
        code_run_names.WAIT_CHECK_VERB,
        repo,
        code_run_names.CHECK_RESTART_FLAG,
        code_run_names.CHECK_FLAGS_MARK,
        *words,
    )
    print(f"If you made these changes yourself, run `{restart}`.")


def start_or_join_check(repo, folder, restart, words):
    """The CheckRun to wait on: the running one of the same base, plan and phase while the code has not moved, else a
    new one. None when the running one had to be stopped and did not end."""
    flags = check_flags(words)
    base = full_check_receipt.resolve_check_base(repo, flags.base)
    if base is None:
        raise UsageError(f"--base {flags.base} names no commit in {repo}")
    plan = str(pathlib.Path(flags.plan).resolve()) if flags.plan else None
    log = str(pathlib.Path(flags.log).resolve())

    running = waited_check.recorded_run(folder)
    if running is None or not check_is_live(folder, running):
        return start_check(repo, folder, base, plan, log, flags)
    if running.identity != (base, plan, flags.phase):
        raise UsageError(
            f"a targeted check of base {running.base}, plan {running.plan}, phase {running.phase} already runs; wait "
            f"for it with `{code_wait_command(code_run_names.WAIT_CHECK_VERB, repo)}` first"
        )

    moves = waited_check.tree_moves(running)
    if not restart and not waited_check.code_moved(running, moves):
        print_join(repo, words, moves)
        return running
    if not stop_check(folder, running):
        return None
    return start_check(repo, folder, base, plan, log, flags)


def report_check_end(folder):
    print_check_output(folder)
    exit_file = folder / waited_check.EXIT_FILE
    returncode = recorded_returncode(exit_file)
    if returncode is None or returncode < 0:
        print(f"The targeted check {end_text(returncode, exit_file)}: it left no result.")
        return NO_RESULT_EXIT
    return returncode


def wait_check(repo, start):
    """`start` is (restart, the check's flags), or None to only wait."""
    repo = str(pathlib.Path(repo).resolve())
    folder = phase_dir(repo)
    began = time.monotonic()
    if start is None:
        run = waited_check.recorded_run(folder)
        if run is None:
            raise UsageError(f"no targeted check of {repo} is recorded; start one with the flags after `--`")
    else:
        restart, words = start
        run = start_or_join_check(repo, folder, restart, words)
    if run is None:
        return NO_RESULT_EXIT

    # Stopping an old check comes out of this call's wait, so the call stays under its Bash timeout.
    seconds_left = max(0, WAIT_SECONDS - (time.monotonic() - began))
    if not check_has_ended(folder, run, seconds_left):
        print_run_again(code_run_names.WAIT_CHECK_VERB, repo)
        return code_run_names.CHECK_STILL_RUNNING_EXIT
    return report_check_end(folder)


def check_arguments(words):
    """(repo, (restart, the check's flags) or None for a wait alone) of the words after the check verb."""
    if len(words) == 1:
        return words[0], None
    start = code_run_names.check_start(words)
    if start is None:
        raise UsageError(f"expected `check <repo>` or `check <repo> [--restart] -- <flags>`, got {words}")
    return words[0], start


def new_finished_transcript(agent_id, printed):
    # Each poll parses the transcript once; that parse decides both "finished" and "newer than the printed report".
    transcript = agent_transcript(agent_id)
    if transcript is None:
        return None
    read = loop_transcript.LoopTranscript(transcript)
    if not (loop_transcript.finished_by_meta(transcript) or read.handback_lines):
        return None
    if printed and report_line(read) <= printed["line"]:
        return None
    return transcript


def print_still_working(agent_id, printed):
    print(STILL_WORKING)
    transcript = agent_transcript(agent_id)
    if transcript is None or not printed:
        return
    # The stored line is 0-based; editors and Read offsets count from 1.
    print(
        f"The agent's last report (line {printed['line'] + 1}) was printed by an earlier wait at {printed['time']}. "
        f"This wait prints only a newer report. When the agent was not resumed, read {transcript}."
    )


def agent_report(agent_id):
    """The lines to print for the agent's newest unprinted report, recorded as printed; None while the agent still
    works after WAIT_SECONDS."""
    printed = printed_report(agent_id)
    transcript = script_utils.wait_for(lambda: new_finished_transcript(agent_id, printed), WAIT_SECONDS, POLL_SECONDS)
    if not transcript:
        return None

    read = settled_agent_read(transcript)
    report = report_of(read)
    if not report.strip():
        return [f"{NO_REPORT} Transcript: {transcript}"]
    lines = [report]
    asked = printed.get(PLAN_IMPACT_ASKED_KEY, False)
    if is_coder_transcript(transcript):
        impact_lines, asked = plan_impact_lines(agent_id, transcript, report, asked)
        lines += impact_lines
    record_printed_report(agent_id, report_line(read), asked)
    return lines


def wait_agent(agent_id):
    printed = printed_report(agent_id)
    lines = agent_report(agent_id)
    if lines is None:
        print_still_working(agent_id, printed)
        return 0
    for line in lines:
        print(line)
    return 0


def run(argv):
    if len(argv) == 3 and argv[1] == code_run_names.WAIT_AGENT_VERB:
        return wait_agent(checked_agent_id(argv[2]))
    if len(argv) >= 3 and argv[1] == code_run_names.WAIT_CHECK_VERB:
        repo, start = check_arguments(argv[2:])
        return wait_check(repo, start)
    raise UsageError(f"unknown arguments {argv[1:]}")


def main(argv):
    try:
        return run(argv)
    except UsageError as error:
        print(f"code_wait: {error}\n{__doc__}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
