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

import loop_transcript
import script_utils
import stored_result
from code_run_names import (
    AFTER_CODER_VERB,
    CHECK_JOINED_LINE,
    FULL_CHECK_SCRIPT,
    PHASE_CHANGE_FILE_SCRIPT,
    PHASE_SCRIPT,
    PHASE_START_SCRIPT,
    PHASE_START_VERB,
    PLAN_EDIT_SCRIPT,
    REVIEW_RUNS_LINE,
    TARGETED_FLAG,
    TICK_VERB,
    WAIT_CHECK_VERB,
    WAIT_REVIEW_VERB,
    WAIT_SCRIPT,
)
from fork_review_commands import (
    TargetedCheck,
    call_path,
    is_incomplete_stop_write,
    names_unread_script_call,
    phase_start_details,
    placed_script_calls,
    starts_review,
    targeted_check,
    waited_check_call,
)
from launched_command import script_call_arguments

# The first record of a code-fork is the skill text, which opens with the skill's base directory.
SKILL_BASE = re.compile(rf"\A{re.escape(script_utils.SKILL_BASE_MARKER)} \S*/skills/code\s*\n")

CLOSE_BRANCH_SKILLS = frozenset({"close-branch", "claude:close-branch"})


class Tick(NamedTuple):
    line: int
    plan: str
    phase: str | None


@dataclasses.dataclass
class Segment:
    """One phase of the run. coder_line is the line of the first coder dispatch, None when the phase dispatched none.
    Every *_lines field holds transcript line numbers, oldest first; stop_lines holds only the stops written since the
    last coder dispatch or successful tick. phase is the <N> of a `phase_start.py --phase`
    call, and repo the folder the phase's calls ran in."""

    coder_line: int | None = None
    review_start_lines: list = dataclasses.field(default_factory=list)
    review_wait_lines: list = dataclasses.field(default_factory=list)
    stop_lines: list = dataclasses.field(default_factory=list)
    phase: str | None = None
    plan: str | None = None
    repo: str | None = None
    ticks: list = dataclasses.field(default_factory=list)
    checks: list = dataclasses.field(default_factory=list)
    pending_check_lines: set = dataclasses.field(default_factory=set)
    change_file_lines: list = dataclasses.field(default_factory=list)
    unread_call_lines: list = dataclasses.field(default_factory=list)


class Pending(NamedTuple):
    """A call whose result decides evidence: its segment and its kind."""

    segment: Segment
    kind: str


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
    if after(segment.stop_lines, segment.coder_line) or driver_reviewed(segment):
        return True
    return loop_finished(segment)


class ForkReader:
    """Reads a code-fork transcript line by line into phase segments."""

    def __init__(self):
        self.segments = [Segment()]
        self.pending = {}
        self.pending_ends = {}
        self.background_checks = {}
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
        elif name == "Write" and is_incomplete_stop_write(tool_input):
            self.pending[call_id] = Pending(self.segments[-1], "stop")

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
            self.pending[call_id] = Pending(segment, "change_file")

    def read_agent_call(self, line_number, tool_input):
        segment = self.segments[-1]
        subagent_type = tool_input.get("subagent_type")
        if not isinstance(subagent_type, str):
            return
        if not script_utils.CODERS.match(subagent_type):
            return
        segment.stop_lines.clear()
        if segment.coder_line is None:
            segment.coder_line = line_number

    def read_result(self, line_number, record, block):
        call_id = block.get("tool_use_id")
        is_error = bool(block.get("is_error"))
        tool_result = record.get("toolUseResult")
        task_id = tool_result.get("backgroundTaskId") if isinstance(tool_result, dict) else None
        if not is_error and task_id and self.track_background_check(call_id, task_id):
            return
        output = loop_transcript.text_of(block.get("content"))
        self.read_end_result(call_id, is_error, line_number, record, output)
        pending = self.pending.get(call_id)
        if pending is None:
            return
        segment = pending.segment
        if pending.kind == "after_coder":
            preview = loop_transcript.text_of(block.get("content"))
            self.take_after_coder_output(segment, line_number, full_output(record, preview))
        elif pending.kind == "stop" and not is_error:
            segment.stop_lines.append(line_number)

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
                    segment.ticks.append(end)
                    segment.stop_lines.clear()
            else:
                segment.pending_check_lines.discard(end.line)
                joined = end.waited and not end.bare and (output is None or CHECK_JOINED_LINE in output)
                segment.checks.append(dataclasses.replace(end, finished=timestamp, failed=is_error, joined=joined))

    @staticmethod
    def take_after_coder_output(segment, line_number, output):
        if REVIEW_RUNS_LINE in output:
            segment.review_start_lines.append(line_number)
            segment.review_wait_lines.append(line_number)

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
        """A call the harness moved to the background prints into the output file its task notification names."""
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
