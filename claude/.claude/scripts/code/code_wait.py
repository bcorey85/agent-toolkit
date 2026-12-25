#!/usr/bin/env python3
"""Wait inside a code-fork for a background subagent.

    python3 ~/.claude/scripts/code/code_wait.py agent <agent id>

A nested Agent call in a code-fork that returns only an agent id (a background dispatch) has no report yet, and a
code-fork that ends its turn hands back, so the code-fork waits here instead.
`agent` waits for the subagent's transcript to finish and prints its hand-back report, only a report no earlier wait
printed, and never a report older than the last message sent to the agent: a resumed agent's old report is not
its answer.
Each call waits at most WAIT_SECONDS, then says to run the same command again.
After a coder's report it prints one more line group: `PLAN-IMPACT-RECORDS: <json>` when the report's plan impact
reads, `PLAN-IMPACT-REFUSED:` with the fixed form and a SendMessage step when it does not and the coder was not asked
before, and `PLAN-IMPACT-STOP:` when it still does not after the coder was asked once.
"""

import datetime
import json
import pathlib
import re
import sys

SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(SCRIPTS_DIR / "lib")]
import code_run_names
import loop_transcript
import plan_impact
import script_utils
import session_registry
from code_run_names import NO_REPORT, STILL_WORKING
from harness_limits import BACKGROUND_AFTER_SECONDS

# Under the harness's BACKGROUND_AFTER_SECONDS, so the wait returns in the foreground. A call whose own Bash timeout is
# shorter moves to the background at that timeout.
WAIT_SECONDS = BACKGROUND_AFTER_SECONDS - 30
POLL_SECONDS = 5
# How long a finished agent's empty report is re-read before it counts as no report.
SETTLE_SECONDS = 3
SETTLE_POLL_SECONDS = 0.25
PLAN_IMPACT_REFUSED = "PLAN-IMPACT-REFUSED:"
PLAN_IMPACT_STOP = "PLAN-IMPACT-STOP:"
PLAN_IMPACT_ASKED_KEY = "plan_impact_asked"
AGENT_ID = re.compile(r"a[0-9a-f]{16}")
AGENT_ID_FORM = "the agentId an Agent call returned: `a` and 16 hex digits"
# One JSON file per agent id: the report line an agent wait printed last. Agent ids are global and the fork's cwd is
# not fixed, so the record sits outside any repo.
AGENT_REPORTS_DIR = pathlib.Path.home() / ".claude" / "state" / "agent-reports"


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


def new_finished_transcript(agent_id, printed):
    # Each poll parses the transcript once; that parse decides both "finished" and "newer than the printed report".
    transcript = agent_transcript(agent_id)
    if transcript is None:
        return None
    read = loop_transcript.LoopTranscript(transcript)
    if not (loop_transcript.finished_by_meta(transcript) or read.handback_lines):
        return None
    if report_line(read) < read.last_message_line:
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


def take_agent_report(agent_id):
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
    lines = take_agent_report(agent_id)
    if lines is None:
        print_still_working(agent_id, printed)
        return 0
    for line in lines:
        print(line)
    return 0


def run(argv):
    if len(argv) == 3 and argv[1] == code_run_names.WAIT_AGENT_VERB:
        return wait_agent(checked_agent_id(argv[2]))
    raise UsageError(f"unknown arguments {argv[1:]}")


def main(argv):
    try:
        return run(argv)
    except UsageError as error:
        print(f"code_wait: {error}\n{__doc__}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
