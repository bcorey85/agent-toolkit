"""fork_review_transcript.py: single-pass reader of a code-fork transcript into phase segments and transcript-only
segment predicates.

Reads a code-fork's JSONL transcript once (`read_fork_review`), grouping its tool calls, tool results, and background
notifications into per-phase `Segment` records. Also holds the transcript-only predicates (`segment_reviewed`,
`loop_finished`, `phase_ticks`, `last_phase_check`, `after`) shared between the reader and
`lib/fork_review.py`."""

import dataclasses
import os
import pathlib
import re
from typing import NamedTuple

import loop_transcript
import script_utils
from code_run_names import (
    CHECK_JOINED_LINE,
    FULL_CHECK_SCRIPT,
    PHASE_CHANGE_FILE_SCRIPT,
    PHASE_START_SCRIPT,
    PLAN_EDIT_SCRIPT,
    TARGETED_FLAG,
    TICK_VERB,
    WAIT_CHECK_VERB,
    WAIT_SCRIPT,
)
from fork_review_commands import (
    TargetedCheck,
    call_path,
    is_incomplete_stop_text,
    names_unread_script_call,
    phase_start_details,
    placed_script_calls,
    run_folder_stop,
    runs_write_stop,
    stop_text_written_in_call,
    targeted_check,
    waited_check_call,
)
from launched_command import script_call_arguments
from stop_file_names import STOP_FILE

# A code-fork opens with the skill text, which starts with the skill's base directory. The harness can write
# queued_command attachment records ahead of it.
SKILL_BASE = re.compile(rf"\A{re.escape(script_utils.SKILL_BASE_MARKER)} \S*/skills/code\s*\n")

CLOSE_BRANCH_SKILLS = frozenset({"close-branch", "claude:close-branch"})


class Tick(NamedTuple):
    line: int
    plan: str
    phase: str | None


@dataclasses.dataclass
class Segment:
    """One phase of the run. coder_line is the line of the first coder dispatch, None when the phase dispatched none.
    Every *_lines field holds transcript line numbers, oldest first; stop_lines holds only the incomplete stop written
    since the last coder dispatch or successful tick, and not replaced by a later write of stop.md. phase is the <N>
    of a `phase_start.py --phase` call, and repo the folder the phase's calls ran in."""

    coder_line: int | None = None
    stop_lines: list = dataclasses.field(default_factory=list)
    phase: str | None = None
    plan: str | None = None
    repo: str | None = None
    ticks: list = dataclasses.field(default_factory=list)
    checks: list = dataclasses.field(default_factory=list)
    pending_check_lines: set = dataclasses.field(default_factory=set)
    change_file_lines: list = dataclasses.field(default_factory=list)
    unread_call_lines: list = dataclasses.field(default_factory=list)


class StopCall(NamedTuple):
    """A call that writes stop.md. content is None for write_stop.py, whose text is read from disk."""

    segment: Segment
    stop: pathlib.Path
    content: str | None
    started: str | None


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


def is_queued_command(record):
    attachment = record.get("attachment")
    if record.get("type") != "attachment" or not isinstance(attachment, dict):
        return False
    return attachment.get("type") == "queued_command"


def after(lines, line_number):
    return any(line > line_number for line in lines)


def phase_ticks(segment):
    """The tick calls of the segment's phase after its first coder dispatch."""
    return [
        tick
        for tick in segment.ticks
        if tick.line > segment.coder_line and tick.phase is not None and tick.phase == segment.phase
    ]


def continues_check(previous, check):
    """Whether `check` is one more `code_wait.py check` call of the check `previous` stands for."""
    if not (previous.waited and check.waited) or previous.repo != check.repo:
        return False
    if check.bare:
        return True
    return (previous.base, previous.plan, previous.phase) == (check.base, check.plan, check.phase)


def chained_checks(checks):
    """The targeted checks by call order, the consecutive wait calls of one check folded into one: it starts at the
    first call and ends as the last one did. A chain that opens on a call that started nothing names no base."""
    chained = []
    for check in sorted(checks, key=lambda check: check.line):
        previous = chained[-1] if chained else None
        if previous and continues_check(previous, check):
            # Only a call that started a run names the log that run writes.
            log = previous.log if check.bare or check.joined else check.log
            chained[-1] = dataclasses.replace(
                previous, line=check.line, log=log, finished=check.finished, failed=check.failed
            )
        elif check.joined:
            chained.append(dataclasses.replace(check, base=None))
        else:
            chained.append(check)
    return chained


def last_phase_check(segment):
    """The latest targeted attempt by call order, even if an earlier attempt finished later."""
    checks = (check for check in reversed(chained_checks(segment.checks)) if check.line > segment.coder_line)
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
    if after(segment.stop_lines, segment.coder_line):
        return True
    return loop_finished(segment)


class ForkReader:
    """Reads a code-fork transcript line by line into phase segments."""

    def __init__(self):
        self.segments = [Segment()]
        self.change_file_calls = {}
        self.pending_ends = {}
        self.background_checks = {}
        self.stop_calls = {}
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
            self.read_agent_call(line_number, tool_input)
        elif name == "Write":
            self.read_write_call(record, call_id, tool_input)

    def read_write_call(self, record, call_id, tool_input):
        segment = self.segments[-1]
        file_path = str(tool_input.get("file_path") or "")
        if os.path.basename(file_path) != STOP_FILE:
            return
        stop = run_folder_stop(segment.repo or record.get("cwd"))
        if stop and pathlib.Path(file_path).resolve() == stop:
            content = str(tool_input.get("content"))
            self.stop_calls[call_id] = StopCall(segment, stop, content, record.get("timestamp"))

    def read_bash_call(self, line_number, record, call_id, command):
        if not isinstance(command, str):
            return

        cwd = record.get("cwd")
        # A phase_start.py call opens a new phase only after a phase that needs no review or got one: a code-fork
        # also calls it mid-phase to read the run state, and a resumed code-fork's tick coder comes before its first
        # call.
        start_calls = script_call_arguments(command, PHASE_START_SCRIPT)
        if start_calls and segment_reviewed(self.segments[-1]):
            self.segments.append(Segment())
        segment = self.segments[-1]
        if names_unread_script_call(command):
            segment.unread_call_lines.append(line_number)
        for words, folder in placed_script_calls(command, cwd, PHASE_START_SCRIPT):
            plan, phase = phase_start_details(words)
            segment.phase = phase or segment.phase
            segment.plan = call_path(folder, plan) or segment.plan
            segment.repo = folder or segment.repo
        if runs_write_stop(command):
            # The run's own repo, never the folder the call moved to: that may be another run's.
            stop = run_folder_stop(segment.repo or cwd)
            if stop:
                self.stop_calls[call_id] = StopCall(segment, stop, None, record.get("timestamp"))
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
        checks = []
        for call, folder in placed_script_calls(command, cwd, FULL_CHECK_SCRIPT):
            if TARGETED_FLAG in call:
                checks.append((targeted_check(line_number, call, folder, timestamp), folder))
        for call, folder in placed_script_calls(command, cwd, WAIT_SCRIPT):
            if call[:1] == [WAIT_CHECK_VERB]:
                checks.append((waited_check_call(line_number, call, folder, timestamp), folder))
        for check, folder in checks:
            ends.append(check)
            segment.pending_check_lines.add(line_number)
            segment.repo = segment.repo or folder
        if ends:
            self.pending_ends[call_id] = (segment, tuple(ends))
        if any("--branch" not in call for call in script_call_arguments(command, PHASE_CHANGE_FILE_SCRIPT)):
            self.change_file_calls[call_id] = segment

    def read_agent_call(self, line_number, tool_input):
        segment = self.segments[-1]
        subagent_type = tool_input.get("subagent_type")
        if not isinstance(subagent_type, str):
            return
        if not script_utils.CODERS.match(subagent_type):
            return
        segment.stop_lines.clear()
        self.stop_calls.clear()
        if segment.coder_line is None:
            segment.coder_line = line_number

    def read_result(self, line_number, record, block):
        call_id = block.get("tool_use_id")
        is_error = bool(block.get("is_error"))
        task_id = loop_transcript.background_task_id(record)
        if not is_error and task_id and self.track_background_check(call_id, task_id):
            return
        output = loop_transcript.text_of(block.get("content"))
        self.read_end_result(call_id, is_error, line_number, record, output)
        stop_call = self.stop_calls.pop(call_id, None)
        if stop_call is not None:
            self.read_stop_result(stop_call, is_error, line_number, record, output)

    def read_stop_result(self, stop_call, is_error, line_number, record, output):
        """A call that replaced stop.md drops the earlier stop; its own text counts when it says incomplete."""
        by_helper = stop_call.content is None
        # write_stop.py prints the path it wrote, and a later step of its command can still fail the call.
        wrote = str(stop_call.stop) in output.splitlines() if by_helper else not is_error
        if not wrote:
            return
        stop_call.segment.stop_lines.clear()
        if is_error:
            return
        text = stop_call.content
        if by_helper:
            text = stop_text_written_in_call(stop_call.stop, stop_call.started, record.get("timestamp"))
        if is_incomplete_stop_text(text):
            stop_call.segment.stop_lines.append(line_number)

    def track_background_check(self, call_id, task_id):
        ended = self.pending_ends.get(call_id)
        if ended is None:
            return False
        _segment, ends = ended
        if not any(isinstance(end, TargetedCheck) for end in ends):
            return False
        self.background_checks[task_id] = call_id
        return True

    def read_end_result(self, call_id, is_error, line_number, record, output=None):
        """Only successful ticks count; retain failed checks so they cannot look like no check was run. `output` is
        None for a background call, whose flagged check call then counts as one that started nothing."""
        change_file_segment = self.change_file_calls.get(call_id)
        if change_file_segment is not None and not is_error:
            change_file_segment.change_file_lines.append(line_number)
        ended = self.pending_ends.pop(call_id, None)
        if ended is None:
            return
        segment, ends = ended
        timestamp = record.get("timestamp")
        for end in ends:
            if isinstance(end, Tick):
                if not is_error:
                    segment.ticks.append(end)
                    segment.stop_lines.clear()
                    self.stop_calls.clear()
            else:
                segment.pending_check_lines.discard(end.line)
                joined = end.waited and not end.bare and (output is None or CHECK_JOINED_LINE in output)
                segment.checks.append(dataclasses.replace(end, finished=timestamp, failed=is_error, joined=joined))

    def read_background_checks(self, carrier, line_number, record):
        for task_id, body in loop_transcript.task_notifications(carrier):
            call_id = self.background_checks.get(task_id)
            if call_id is None:
                continue
            tool = loop_transcript.NOTIFICATION.search(body)
            if tool and tool.group(1) != call_id:
                continue
            self.background_checks.pop(task_id)
            _header, _tag, status = body.partition("<status>")
            self.read_end_result(call_id, not status.startswith("completed</status>"), line_number, record)

    def read_notifications(self, line_number, record):
        """A check the harness moved to the background ends at its task notification."""
        carrier = loop_transcript.notification_carrier(record)
        if self.background_checks:
            self.read_background_checks(carrier, line_number, record)


def read_fork_review(transcript_path):
    """The ForkReview of a code-fork transcript, read in one pass, with whether the code-fork's own calls include a
    Skill call of /close-branch. A transcript whose first record after any leading queued_command attachments is not
    the /code skill text is not a code run and is not read further. Nor is one with no such record."""
    reader = ForkReader()
    seen_skill_text = False
    with open(transcript_path, encoding="utf-8", errors="replace") as transcript:
        for line_number, line in enumerate(transcript):
            if seen_skill_text:
                reader.read_line(line_number, line)
                continue

            record = script_utils.transcript_record(line)
            if record is None or is_queued_command(record):
                continue
            if not SKILL_BASE.match(string_content(record)):
                return ForkReview(False, reader.segments, False)
            seen_skill_text = True
    return ForkReview(seen_skill_text, reader.segments, reader.ran_close_branch)
