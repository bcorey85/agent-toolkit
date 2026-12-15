"""fork_review_transcript.py: single-pass reader of a code-fork transcript into phase segments and transcript-only
segment predicates.

Reads a code-fork's JSONL transcript once (`read_fork_review`), grouping its tool calls, tool results, and background
notifications into per-phase `Segment` records. Also holds the transcript-only predicates (`segment_reviewed`,
`loop_finished`, `driver_reviewed`, `phase_ticks`, `last_phase_check`, `after`) shared between the reader and
`lib/fork_review.py`."""

import dataclasses
import os
import pathlib
import re
import sys
from typing import NamedTuple

import code_run_folder
import loop_transcript
import script_utils
import stored_result
from agent_names import TEST_REVIEWER_AGENT_TYPE
from code_run_names import (
    AFTER_CODER_VERB,
    FULL_CHECK_SCRIPT,
    NO_REPORT,
    PHASE_BASE_FILE,
    PHASE_CHANGE_FILE_SCRIPT,
    PHASE_SCRIPT,
    PHASE_START_SCRIPT,
    PHASE_START_VERB,
    PLAN_EDIT_SCRIPT,
    REVIEW_RUNS_LINE,
    STILL_WORKING,
    TARGETED_FLAG,
    TICK_VERB,
    WAIT_AGENT_VERB,
    WAIT_REVIEW_VERB,
    WAIT_SCRIPT,
)
from fork_review_commands import (
    TargetedCheck,
    call_path,
    is_incomplete_stop_text,
    is_run_folder_stop,
    names_unread_script_call,
    phase_start_details,
    placed_script_calls,
    starts_review,
    targeted_check,
)
from launched_command import script_call_arguments

# The first record of a code-fork is the skill text, which opens with the skill's base directory.
SKILL_BASE = re.compile(rf"\A{re.escape(script_utils.SKILL_BASE_MARKER)} \S*/skills/code\s*\n")

CLOSE_BRANCH_SKILLS = frozenset({"close-branch", "claude:close-branch"})


class Tick(NamedTuple):
    line: int
    plan: str
    phase: str | None


class Stop(NamedTuple):
    path: str
    text: str


@dataclasses.dataclass
class Segment:
    """One phase of the run. coder_line is the line of the first coder dispatch, None when the phase dispatched none.
    Every *_lines field holds transcript line numbers, oldest first. phase is the <N> of a `phase_start.py --phase`
    call, and repo the folder the phase's calls ran in."""

    coder_line: int | None = None
    review_start_lines: list = dataclasses.field(default_factory=list)
    review_wait_lines: list = dataclasses.field(default_factory=list)
    started: bool = False
    stop: Stop | None = None
    phase: str | None = None
    plan: str | None = None
    repo: str | None = None
    ticks: list = dataclasses.field(default_factory=list)
    checks: list = dataclasses.field(default_factory=list)
    pending_check_lines: set = dataclasses.field(default_factory=set)
    change_file_lines: list = dataclasses.field(default_factory=list)
    test_report_lines: list = dataclasses.field(default_factory=list)
    unread_call_lines: list = dataclasses.field(default_factory=list)


class Pending(NamedTuple):
    """A call whose result decides evidence: its segment and its kind."""

    segment: Segment
    kind: str
    stop: Stop | None = None


class ForkReview(NamedTuple):
    is_code_run: bool
    segments: list
    ran_close_branch: bool


def string_content(record):
    """The message content of a record when it is one string, else an empty string."""
    message = record.get("message")
    if not isinstance(message, dict):
        return ""
    content = message.get("content")
    if not isinstance(content, str):
        return ""
    return content


def full_output(record, preview):
    """The whole text of a result: the stored file's when the row names one and it can be read, else `preview`."""
    stored_path = stored_result.persisted_output_path(record)
    if stored_path is None:
        return preview
    try:
        return pathlib.Path(stored_path).read_text(encoding="utf-8", errors="replace")
    except OSError as error:
        print(f"fork-review: cannot read the stored result {stored_path}: {error}", file=sys.stderr)
        return preview


def printed_phase_base(repo, record, block):
    """A later command in the same Bash call can fail after phase_start saved and printed the base."""
    folder = code_run_folder.phase_dir_or_none(repo) if repo else None
    if not folder:
        return False
    try:
        base = (folder / PHASE_BASE_FILE).read_text().strip()
    except FileNotFoundError:
        return False
    except (OSError, UnicodeError) as error:
        print(f"fork-review: cannot check the phase base in {folder}: {error}", file=sys.stderr)
        return False
    preview = loop_transcript.text_of(block.get("content"))
    return bool(base) and base in full_output(record, preview).splitlines()


def incomplete_stop_saved(segment):
    """Whether the phase's last saved report, written after its last coder dispatch, says it did not end."""
    return segment.stop is not None and is_incomplete_stop_text(segment.stop.text)


def after(lines, line_number):
    return any(line > line_number for line in lines)


def driver_reviewed(segment):
    """Whether the scripted loop's driver started after the first coder dispatch and was waited on."""
    for start_line in segment.review_start_lines:
        if start_line <= segment.coder_line:
            continue
        if any(wait_line >= start_line for wait_line in segment.review_wait_lines):
            return True
    return False


def phase_ticks(segment):
    """The tick calls of the segment's phase after its first coder dispatch."""
    return [
        tick
        for tick in segment.ticks
        if tick.line > segment.coder_line and tick.phase is not None and tick.phase == segment.phase
    ]


def last_phase_check(segment):
    """The latest targeted attempt by call order, even if an earlier attempt finished later."""
    checks = (check for check in reversed(segment.checks) if check.line > segment.coder_line)
    return max(checks, key=lambda check: check.line, default=None)


def loop_finished(segment):
    """No post-coder targeted check is pending, the latest attempt did not fail, and either the plan has a tick
    or a passing change-file result appears after the latest targeted call."""
    if after(segment.pending_check_lines, segment.coder_line):
        return False
    check = last_phase_check(segment)
    if check and check.failed:
        return False
    if segment.phase is not None:
        return bool(phase_ticks(segment))
    return check is not None and after(segment.change_file_lines, check.line)


def segment_reviewed(segment):
    """Whether a phase needs no review or got one, read from the transcript alone."""
    if segment.coder_line is None:
        return True
    if after(segment.unread_call_lines, segment.coder_line):
        return False
    if incomplete_stop_saved(segment) or driver_reviewed(segment):
        return True
    return loop_finished(segment)


class ForkReader:
    """Reads a code-fork transcript line by line into phase segments."""

    def __init__(self):
        self.segments = [Segment()]
        self.pending = {}
        self.pending_ends = {}
        self.background_checks = {}
        self.waited_agents = {}
        self.awaited_test_reports = {}
        self.ran_close_branch = False

    def read_line(self, line_number, line):
        record = script_utils.transcript_record(line)
        if record is None:
            return
        # Before the own-calls test: a queued notification is an attachment record.
        self.read_notifications(line_number, record)
        if not script_utils.makes_own_calls(record):
            return

        for block in script_utils.record_blocks(record, "tool_result"):
            self.read_result(line_number, record, block)
        for block in script_utils.record_blocks(record, "tool_use"):
            self.read_call(line_number, record, block)

    def read_call(self, line_number, record, block):
        name = block.get("name")
        call_id = block.get("id")
        tool_input = script_utils.block_input(block)
        if name == "Skill" and tool_input.get("skill") in CLOSE_BRANCH_SKILLS:
            self.ran_close_branch = True
        elif name == "Bash":
            self.read_bash_call(line_number, record, call_id, tool_input.get("command"))
        elif name == "Agent":
            self.read_agent_call(line_number, call_id, tool_input)
        elif name == "Write":
            path = tool_input.get("file_path")
            text = tool_input.get("content")
            segment = self.segments[-1]
            if isinstance(path, str) and is_run_folder_stop(path, segment) and isinstance(text, str):
                segment.stop = None
                self.pending[call_id] = Pending(segment, "stop", Stop(path, text))

    def read_bash_call(self, line_number, record, call_id, command):
        if not isinstance(command, str):
            return

        cwd = record.get("cwd")
        # A phase_start.py call opens a new phase only after a phase that needs no review or got one: a code-fork
        # also calls it mid-phase to read the run state, and a resumed code-fork's tick coder comes before its first
        # call.
        start_calls = script_call_arguments(command, PHASE_START_SCRIPT)
        phase_calls = script_call_arguments(command, PHASE_SCRIPT)
        starts_phase = start_calls or any(call[:1] == [PHASE_START_VERB] for call in phase_calls)
        if starts_phase and segment_reviewed(self.segments[-1]):
            self.segments.append(Segment())
        segment = self.segments[-1]
        if names_unread_script_call(command):
            segment.unread_call_lines.append(line_number)
        for words, folder in placed_script_calls(command, cwd, PHASE_START_SCRIPT):
            plan, phase = phase_start_details(words)
            segment.phase = phase or segment.phase
            segment.plan = call_path(folder, plan) or segment.plan
            segment.repo = folder or segment.repo
            self.pending[call_id] = Pending(segment, "start")
        if starts_review(command):
            segment.review_start_lines.append(line_number)
            segment.review_wait_lines.append(line_number)
        if any(call[:1] == [AFTER_CODER_VERB] for call in phase_calls):
            self.pending[call_id] = Pending(segment, "after_coder")
        wait_calls = script_call_arguments(command, WAIT_SCRIPT)
        if any(call[:1] == [WAIT_REVIEW_VERB] for call in wait_calls):
            segment.review_wait_lines.append(line_number)
        self.read_loop_end_calls(line_number, record, call_id, command)

    def read_loop_end_calls(self, line_number, record, call_id, command):
        """The prose loop's end of a phase: its targeted check, the change-file check and the tick."""
        segment = self.segments[-1]
        cwd = record.get("cwd")
        ends = []
        for call, folder in placed_script_calls(command, cwd, PLAN_EDIT_SCRIPT):
            if call[:1] == [TICK_VERB] and len(call) >= 2:
                plan = os.path.join(folder or segment.repo or "", os.path.expanduser(call[1]))
                ends.append(Tick(line_number, plan, call[2] if len(call) >= 3 else None))
        timestamp = record.get("timestamp")
        for call, folder in placed_script_calls(command, cwd, FULL_CHECK_SCRIPT):
            if TARGETED_FLAG in call:
                check = targeted_check(line_number, call, folder, timestamp)
                ends.append(check)
                segment.pending_check_lines.add(line_number)
                segment.repo = segment.repo or folder
        if ends:
            self.pending_ends[call_id] = (segment, tuple(ends))
        if any("--branch" not in call for call in script_call_arguments(command, PHASE_CHANGE_FILE_SCRIPT)):
            self.pending[call_id] = Pending(segment, "change_file")
        self.read_agent_wait(call_id, command)

    def read_agent_wait(self, call_id, command):
        """A `code_wait.py agent <id>` call: its result is the agent's report."""
        for call in script_call_arguments(command, WAIT_SCRIPT):
            if call[:1] == [WAIT_AGENT_VERB] and len(call) >= 2:
                self.waited_agents[call_id] = call[1]

    def read_agent_call(self, line_number, call_id, tool_input):
        segment = self.segments[-1]
        subagent_type = tool_input.get("subagent_type")
        if not isinstance(subagent_type, str):
            return
        if subagent_type == TEST_REVIEWER_AGENT_TYPE:
            self.pending[call_id] = Pending(segment, "test_reviewer")
        if script_utils.CODERS.match(subagent_type):
            segment.stop = None
            if segment.coder_line is None:
                segment.coder_line = line_number

    def read_result(self, line_number, record, block):
        call_id = block.get("tool_use_id")
        is_error = bool(block.get("is_error"))
        tool_result = record.get("toolUseResult")
        task_id = tool_result.get("backgroundTaskId") if isinstance(tool_result, dict) else None
        if not is_error and task_id and self.track_background_check(call_id, task_id):
            return
        self.read_end_result(call_id, is_error, line_number, record)
        if not is_error:
            self.read_agent_wait_result(call_id, line_number, loop_transcript.text_of(block.get("content")).strip())
        pending = self.pending.get(call_id)
        if pending is None:
            return
        segment = pending.segment
        if pending.kind == "after_coder":
            preview = loop_transcript.text_of(block.get("content"))
            self.take_after_coder_output(segment, line_number, full_output(record, preview))
        elif pending.kind == "start" and (not is_error or printed_phase_base(segment.repo, record, block)):
            segment.started = True
            segment.stop = None
        elif pending.kind == "stop" and not is_error:
            segment.stop = pending.stop
        elif pending.kind == "test_reviewer" and not is_error:
            self.take_test_reviewer_result(segment, line_number, loop_transcript.text_of(block.get("content")))

    def track_background_check(self, call_id, task_id):
        ended = self.pending_ends.get(call_id)
        if ended is None:
            return False
        _segment, ends = ended
        if not any(isinstance(end, TargetedCheck) for end in ends):
            return False
        self.background_checks[task_id] = call_id
        return True

    def read_end_result(self, call_id, is_error, line_number, record):
        """Only successful ticks count; retain failed checks so they cannot look like no check was run."""
        pending = self.pending.get(call_id)
        if pending is not None and pending.kind == "change_file" and not is_error:
            pending.segment.change_file_lines.append(line_number)
        ended = self.pending_ends.pop(call_id, None)
        if ended is None:
            return
        segment, ends = ended
        timestamp = record.get("timestamp")
        for end in ends:
            if isinstance(end, Tick):
                if not is_error:
                    segment.stop = None
                    segment.ticks.append(end)
            else:
                segment.pending_check_lines.discard(end.line)
                segment.checks.append(dataclasses.replace(end, finished=timestamp, failed=is_error))

    def read_agent_wait_result(self, call_id, line_number, text):
        """A `code_wait.py agent` call exits 0 also when the agent still runs or left no report; only a printed report
        counts."""
        if text.startswith((STILL_WORKING, NO_REPORT)):
            return
        agent_id = self.waited_agents.get(call_id)
        segment = self.awaited_test_reports.get(agent_id)
        if segment is not None:
            segment.test_report_lines.append(line_number)

    @staticmethod
    def take_after_coder_output(segment, line_number, output):
        if REVIEW_RUNS_LINE in output:
            segment.review_start_lines.append(line_number)
            segment.review_wait_lines.append(line_number)

    def take_test_reviewer_result(self, segment, line_number, text):
        """A foreground dispatch's result is its report; a background dispatch's report comes later as an agent
        message from the agent id it names."""
        launched = loop_transcript.AGENT_ID.search(text) if loop_transcript.ASYNC_LAUNCH in text else None
        if launched is None:
            segment.test_report_lines.append(line_number)
            return
        self.awaited_test_reports[launched.group(1)] = segment

    def read_background_checks(self, carrier, line_number, record):
        for task in loop_transcript.NOTIFIED_TASK.finditer(carrier):
            call_id = self.background_checks.get(task.group(1))
            if call_id is None:
                continue
            body, closing, _rest = carrier[task.end() :].partition("</task-notification>")
            tool = loop_transcript.NOTIFICATION.search(body)
            if not closing or (tool and tool.group(1) != call_id):
                continue
            self.background_checks.pop(task.group(1))
            _header, _tag, status = body.partition("<status>")
            self.read_end_result(call_id, not status.startswith("completed</status>"), line_number, record)

    def read_notifications(self, line_number, record):
        """A call the harness moved to the background prints into the output file its task notification names, and a
        background agent's report arrives as an agent message."""
        carrier = loop_transcript.notification_carrier(record)
        if self.background_checks:
            self.read_background_checks(carrier, line_number, record)
        for call_id, output_file in loop_transcript.notified_output_files(carrier):
            pending = self.pending.get(call_id)
            if pending is None or pending.kind != "after_coder":
                continue
            try:
                output = pathlib.Path(output_file).read_text(encoding="utf-8", errors="replace")
            except OSError as error:
                print(f"fork-review: cannot read the background output {output_file}: {error}", file=sys.stderr)
                continue
            self.take_after_coder_output(pending.segment, line_number, output)
        for agent_id, _report in loop_transcript.AGENT_MESSAGE.findall(carrier):
            self.take_test_report_of(agent_id, line_number)
        for agent_id, result in loop_transcript.NOTIFIED_TASK_RESULT.findall(carrier):
            if result.strip():
                self.take_test_report_of(agent_id, line_number)
        for call_id, report in loop_transcript.NOTIFICATION.findall(carrier):
            pending = self.pending.get(call_id)
            if pending is not None and pending.kind == "test_reviewer" and report:
                pending.segment.test_report_lines.append(line_number)

    def take_test_report_of(self, agent_id, line_number):
        segment = self.awaited_test_reports.get(agent_id)
        if segment is not None:
            segment.test_report_lines.append(line_number)


def read_fork_review(transcript_path):
    """The ForkReview of a code-fork transcript, read in one pass, with whether the code-fork's own calls include a
    Skill call of /close-branch. A transcript whose first record is not the /code skill
    text is not a code run and is not read further."""
    reader = ForkReader()
    seen_first_record = False
    with open(transcript_path, encoding="utf-8", errors="replace") as transcript:
        for line_number, line in enumerate(transcript):
            if seen_first_record:
                reader.read_line(line_number, line)
                continue

            record = script_utils.transcript_record(line)
            if record is None:
                continue
            seen_first_record = True
            if not SKILL_BASE.match(string_content(record)):
                return ForkReview(False, reader.segments, False)
    return ForkReview(seen_first_record, reader.segments, reader.ran_close_branch)
