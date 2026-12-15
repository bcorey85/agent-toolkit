"""fork_review.py: whether a code-fork that dispatched a coder for a phase finished that phase's review, or stopped
before the phase ended with an explicit incomplete stop.

`missing_review_reason` returns REASON with what is missing, or None; `review_gaps` returns the list of what is
missing. A phase counts as reviewed on a finished review or an incomplete stop, read from the code-fork's own
transcript; the last phase's work tree is read too. A shell-expanded base comes from the verified targeted receipt
of the call, not from a shell parser placeholder. It fails open on the transcript: one that is missing, unreadable
or another agent's is never judged. It fails closed on a call of phase_start.py, plan_edit.py or full_check.py that
cannot be read as bash: the phase is not reviewed. gates/turn_end_gate.py (SubagentStop) and code/coder_gate.py
`hook` (SubagentHandback) call it, and neither checks the event name here."""

import dataclasses
import os
import pathlib
import re
import sys
from typing import NamedTuple

import close_pass_boxes
import full_check_receipt
import loop_transcript
import plan_format
import reviewed_tree
import script_utils
import source_paths
import stored_result
from agent_names import FORK_AGENT_TYPE, TEST_REVIEWER_AGENT_TYPE
from bash_ast import read_command, unquote_word
from code_run_names import (
    AFTER_CODER_VERB,
    FULL_CHECK_SCRIPT,
    NO_REPORT,
    PHASE_CHANGE_FILE_SCRIPT,
    PHASE_SCRIPT,
    PHASE_START_SCRIPT,
    PHASE_START_VERB,
    PLAN_EDIT_SCRIPT,
    REVIEW_DRIVER_SCRIPT,
    REVIEW_RUNS_LINE,
    RUN_FOLDER_NAME,
    STILL_WORKING,
    TARGETED_FLAG,
    TICK_VERB,
    WAIT_AGENT_VERB,
    WAIT_REVIEW_VERB,
    WAIT_SCRIPT,
    review_start_flags,
)
from command_words import (
    expand_assigned,
    has_substitution_or_tilde,
    operand_positions,
    path_word,
    unquoted_expanding_word,
    variable_assignments,
    word_names_command,
)
from launched_command import placed_statements, script_call_arguments
from stop_file_names import STOP_FILE
from transcript_time import epoch_of_timestamp

RUNTIME_VALUE = "\0"
TARGETED_VALUE_OPTIONS = frozenset({"--base", "--log", "--plan", "--phase", "--timeout", "--ci-gate"})

# The first record of a code-fork is the skill text, which opens with the skill's base directory.
SKILL_BASE = re.compile(rf"\A{re.escape(script_utils.SKILL_BASE_MARKER)} \S*/skills/code\s*\n")

CLOSE_BRANCH_SKILLS = frozenset({"close-branch", "claude:close-branch"})

# The opening line of the /code phase-complete block (skills/code/phase-end-block.md).
PHASE_COMPLETE = re.compile(r"\A\s*(Phase \S+ complete\b|All phases complete\b)")
RESUME_LINE = re.compile(r"^To go on:\s*\S", re.M)

REASON = (
    "This /code run dispatched a coder for a phase and shows neither a finished review of it nor an incomplete "
    "stop. Finish step 4 of the /code skill: the review loop in `~/.claude/skills/_shared/review-loop.md`, then "
    "step e's change-file check and tick. If the run must stop before the phase ends, write an incomplete stop "
    f"to `<run folder>/{STOP_FILE}` with the Write tool: what stopped and why, then its `To go on:` line. A "
    "phase-complete stop does not count without that review."
)


class Tick(NamedTuple):
    line: int
    plan: str
    phase: str | None


@dataclasses.dataclass(frozen=True)
class TargetedCheck:
    line: int
    base: str | None
    repo: str | None
    plan: str | None
    phase: str | None
    log: str | None
    started: str | None
    finished: str | None = None
    failed: bool = False


@dataclasses.dataclass
class Segment:
    """One phase of the run. coder_line is the line of the first coder dispatch, None when the phase dispatched none.
    Every *_lines field holds transcript line numbers, oldest first. phase is the <N> of a `phase_start.py --phase`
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
    test_report_lines: list = dataclasses.field(default_factory=list)
    unread_call_lines: list = dataclasses.field(default_factory=list)


class Pending(NamedTuple):
    """A call whose result decides evidence: its segment and its kind."""

    segment: Segment
    kind: str


class ForkReview(NamedTuple):
    is_code_run: bool
    segments: list
    ran_close_branch: bool


class HookFork(NamedTuple):
    transcript_path: str
    review: ForkReview


# Per transcript path: the ForkReview read, or the OSError the read raised.
HOOK_FORK_READS = {}


def string_content(record):
    """The message content of a record when it is one string, else an empty string."""
    message = record.get("message")
    if not isinstance(message, dict):
        return ""
    content = message.get("content")
    if not isinstance(content, str):
        return ""
    return content


def starts_review(command):
    """Whether the command itself starts the review driver: a review_driver.py call, or a code_wait.py review call
    that hands it flags after `--`."""
    if script_call_arguments(command, REVIEW_DRIVER_SCRIPT):
        return True
    wait_calls = script_call_arguments(command, WAIT_SCRIPT)
    return any(call[:1] == [WAIT_REVIEW_VERB] and review_start_flags(call[1:]) is not None for call in wait_calls)


def is_run_folder_stop(file_path):
    """Whether a path is the stop file of a /code run folder: `stop.md` in a `code-phase` folder inside a git dir."""
    path = pathlib.PurePath(file_path)
    if path.name != STOP_FILE or path.parent.name != RUN_FOLDER_NAME:
        return False
    return ".git" in path.parts[:-2]


def is_incomplete_stop_text(text):
    """Whether stop text says the phase did not end: no phase-complete opening, a reason line, and a resume line."""
    if not isinstance(text, str) or PHASE_COMPLETE.match(text):
        return False
    if not RESUME_LINE.search(text):
        return False
    reason_lines = [line for line in text.splitlines() if line.strip() and not RESUME_LINE.match(line)]
    return bool(reason_lines)


def is_incomplete_stop_write(tool_input):
    """Whether a Write call's input writes an incomplete stop to a run folder's stop file."""
    file_path = str(tool_input.get("file_path") or "")
    return is_run_folder_stop(file_path) and is_incomplete_stop_text(tool_input.get("content"))


def option_value(words, option):
    """The value of the last `option` in `words`, given as `option value` or `option=value`; None when there is
    none."""
    joined_prefix = option + "="
    for index in range(len(words) - 1, -1, -1):
        word = words[index]
        if word.startswith(joined_prefix):
            return word[len(joined_prefix) :]
        if word == option:
            return words[index + 1] if index + 1 < len(words) else None
    return None


def phase_start_details(words):
    """The plan and phase of `phase_start.py --phase <plan> <N>`."""
    if "--phase" not in words:
        return None, None
    index = words.index("--phase")
    return (words[index + 1], words[index + 2]) if index + 2 < len(words) else (None, None)


def preceding_assignments(node, before):
    """Outer bare assignments in the AST before this call, including `A=... B=...` lists."""
    if node.start >= before:
        return
    if node.kind == "variable_assignment":
        yield node
    elif node.kind in {"program", "list", "variable_assignments"}:
        for child in node.children:
            yield from preceding_assignments(child, before)


def phase_call_word(node, assigned):
    """Read a phase call argument without guessing the result of a runtime expansion."""
    word = unquote_word(node, substitution_as=RUNTIME_VALUE)
    if has_substitution_or_tilde(node):
        word = expand_assigned(word, assigned)
        if node.text.startswith("~"):
            word = path_word(word)
        if "$" in word or "`" in word or word.startswith("~"):
            flag, separator, _value = word.partition("=")
            return flag + separator + RUNTIME_VALUE if separator and flag.startswith("--") else RUNTIME_VALUE
    if unquoted_expanding_word(node):
        return RUNTIME_VALUE
    return word


def phase_call_words(parsed, placed, script_index):
    """Pair the script's argument words with their AST nodes, after the launcher has peeled wrappers."""
    nodes = placed.statement.word_nodes
    nodes = nodes[len(nodes) - len(placed.words) + script_index :]
    known = {"HOME": os.environ.get("HOME", "")}
    if placed.directory:
        known["PWD"] = placed.directory
    for assignment in preceding_assignments(parsed.root, nodes[0].start):
        name = next((child.text for child in assignment.children if child.field == "name"), None)
        value = next((child for child in assignment.children if child.field == "value"), None)
        if name:
            known[name] = phase_call_word(value, known) if value else ""
    return [phase_call_word(node, known) for node in nodes[1:]]


def placed_script_calls(command, cwd, script_name):
    """(the words after the script, the folder the call runs in) for each simple command of `command` that runs
    `script_name`, with `cd` moves from `cwd` followed and the command's own `NAME=value` assignments and `$PWD`
    expanded. The folder is None where the shell's folder is unknown."""
    assigned = variable_assignments(command)
    calls = []
    parsed = read_command(command)
    placed = placed_statements(parsed, cwd or "/", on_unread=lambda _reason: None)
    for placed_command in placed:
        folder = placed_command.directory
        known = {**assigned, "HOME": os.environ.get("HOME", "")}
        if folder:
            known["PWD"] = folder
        words = [expand_assigned(word, known) for word in placed_command.words]
        for index, word in enumerate(words):
            if word_names_command(word, script_name):
                arguments = words[index + 1 :]
                if script_name == PHASE_START_SCRIPT or (
                    script_name == FULL_CHECK_SCRIPT and TARGETED_FLAG in arguments
                ):
                    arguments = phase_call_words(parsed, placed_command, index)
                calls.append((arguments, folder))
                break
    return calls


def call_path(folder, word):
    if not word or RUNTIME_VALUE in word:
        return word
    path = pathlib.Path(word).expanduser()
    if not path.is_absolute() and not folder:
        return None
    return str((pathlib.Path(folder or "/") / path).resolve())


def targeted_check(line, words, folder, timestamp):
    operands = operand_positions(words, TARGETED_VALUE_OPTIONS.__contains__)
    repo_argument = words[operands[0]] if len(operands) == 1 else None
    # full_check resolves the plan relative to its repo, but the log relative to the shell's directory.
    repo = call_path(folder, repo_argument)
    plan = option_value(words, "--plan")
    log = option_value(words, "--log")
    plan_folder = repo if repo and RUNTIME_VALUE not in repo else None
    return TargetedCheck(
        line=line,
        base=option_value(words, "--base"),
        repo=repo,
        plan=call_path(plan_folder, plan),
        phase=option_value(words, "--phase"),
        log=call_path(folder, log),
        started=timestamp,
    )


def names_unread_script_call(command):
    """Whether the command text cannot be read as bash and names a script whose calls place the phase (its start, its
    tick, its targeted check). Such a call gives `placed_script_calls` nothing, so the phase's end is unknown."""
    if read_command(command).readable:
        return False
    placing_scripts = (PHASE_START_SCRIPT, PLAN_EDIT_SCRIPT, FULL_CHECK_SCRIPT)
    return any(script in command for script in placing_scripts)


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
        if segment.coder_line is None and script_utils.CODERS.match(subagent_type):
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
        elif pending.kind == "stop" and not is_error:
            segment.stop_lines.append(line_number)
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
    """Whether the transcript shows the prose loop's end after the first coder dispatch: the phase's tick, or for a
    planless phase a targeted check followed by a change-file check with no error result."""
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


def checked_plan(segment, repo, check):
    """Expected plan from the phase's tick, plus any conflict with the targeted call or phase start."""
    if segment.phase is None:
        if check.plan is not None or check.phase is not None:
            return None, "the targeted check names a plan or phase in a planless run"
        return None, None
    tick = phase_ticks(segment)[-1]
    try:
        plan = phase_plan_file(repo, tick.plan)
        started_plan = phase_plan_file(repo, segment.plan)
    except (OSError, plan_format.PlanFormatError) as error:
        return None, f"the phase plan cannot be resolved: {error}"
    if segment.plan and plan != started_plan:
        return None, "the tick names a different plan from the phase start"
    if check.plan is None and check.phase is None and ticked_close_pass(tick):
        # plan_edit's successful Close tick already required current branch-exit review credit.
        return None, None
    if not check.plan or not check.phase:
        return None, "the targeted check omits the plan or phase"
    if RUNTIME_VALUE not in check.phase and check.phase != segment.phase:
        return None, "the targeted check names a different phase"
    if RUNTIME_VALUE not in check.plan and check.plan != plan:
        return None, "the targeted check names a different plan"
    return plan, None


def phase_plan_file(repo, plan):
    if not plan or RUNTIME_VALUE in plan:
        return None
    path = pathlib.Path(repo) / plan
    return str(plan_format.plan_file_of(path).resolve())


def ticked_close_pass(tick):
    plan = plan_format.plan_file_of(tick.plan)
    try:
        lines = plan.read_text(encoding="utf-8").splitlines()
        boxes = close_pass_boxes.open_boxes_of_ticked_phase(lines, tick.phase, name=tick.plan)
    except (OSError, plan_format.PlanFormatError) as error:
        print(f"fork-review: cannot read the close pass in {tick.plan}: {error}", file=sys.stderr)
        return False
    return boxes is not None


def phase_base(repo, segment, check):
    """Use HEAD without a targeted check; otherwise verify a receipt against a concrete base or use its runtime base."""
    if check is None:
        base = full_check_receipt.resolve_check_base(repo, "HEAD")
        return base, None if base else "the phase base HEAD names no commit"
    if not check.repo or RUNTIME_VALUE in check.repo or script_utils.repo_root(check.repo) != repo:
        return None, "the targeted check does not name the phase's git work tree"
    if not check.base:
        return None, "the targeted check does not name a phase base"

    symbolic = RUNTIME_VALUE in check.base
    base = None if symbolic else full_check_receipt.resolve_check_base(repo, check.base)
    if not symbolic and not base:
        return None, f"the phase base {check.base} names no commit"
    plan, problem = checked_plan(segment, repo, check)
    if problem:
        return None, problem
    phase = segment.phase if check.phase is not None else None
    return receipt_base(repo, check, plan, phase, base)


def receipt_base(repo, check, plan, phase, expected_base):
    log = check.log if check.log and RUNTIME_VALUE not in check.log else None
    started = finished = None
    if check.started is not None or check.finished is not None:
        if not isinstance(check.started, str) or not isinstance(check.finished, str):
            return None, "the targeted check has no call and result timestamps to verify its receipt"
        try:
            started = epoch_of_timestamp(check.started)
            finished = epoch_of_timestamp(check.finished)
        except ValueError as error:
            return None, f"cannot place the targeted check in the transcript: {error}"
    elif any(RUNTIME_VALUE in value for value in (check.plan, check.phase) if value):
        return None, "the targeted check needs an explicit plan and phase when its timestamps are missing"
    scope = full_check_receipt.TargetedCallScope(plan, phase, started, finished, expected_base, log)
    base = full_check_receipt.base_from_targeted_call(repo, scope)
    if not base:
        if started is None and expected_base is None:
            return None, "the symbolic targeted check has no timestamps to verify its receipt; rerun it before handback"
        return None, "no matching finished targeted check covers the work tree as it stands"
    return base, None


def empty_diff(repo, base):
    """Whether the work tree of `repo` holds no change against `base`; None when it cannot be read."""
    try:
        fingerprint = reviewed_tree.tree_fingerprint(repo, base=base)
    except (reviewed_tree.TreeFingerprintError, OSError):
        return None
    return fingerprint == reviewed_tree.NO_CHANGE_FINGERPRINT


def transcript_gaps(segment, repo):
    """What the transcript leaves out of the phase's end: the tick of a planned phase, or for a planless phase with a
    diff, the targeted check and change-file check."""
    if after(segment.pending_check_lines, segment.coder_line):
        return ["a targeted check after the coder has no completion result"]
    check = last_phase_check(segment)
    if check and check.failed:
        return ["the latest targeted check after the coder failed; rerun it before handback"]
    if segment.phase is not None:
        if phase_ticks(segment):
            return []
        return [f"no `plan_edit.py tick` of Phase {segment.phase} came after the coder"]
    if loop_finished(segment) or (repo and check is None and empty_diff(repo, "HEAD")):
        return []
    return ["no targeted check followed by a passing phase_change_file.py came after the coder"]


def plan_gaps(segment):
    plan = phase_ticks(segment)[-1].plan
    try:
        ticked = plan_format.phase_is_done(plan, segment.phase)
    except (OSError, plan_format.PlanFormatError) as error:
        return [f"the plan {plan} cannot be read: {error}"]
    return [] if ticked else [f"the plan {plan} does not mark Phase {segment.phase} done"]


def last_segment_gaps(segment):
    """What keeps the last phase from counting as reviewed; empty when it is reviewed."""
    if segment.coder_line is None:
        return []
    if after(segment.unread_call_lines, segment.coder_line):
        return [
            "a call of phase_start.py, plan_edit.py or full_check.py after the coder cannot be read as bash, so "
            "the phase's end is unknown"
        ]
    if after(segment.stop_lines, segment.coder_line) or driver_reviewed(segment):
        return []
    repo = script_utils.repo_root(segment.repo) if segment.repo else None
    gaps = transcript_gaps(segment, repo)
    if gaps:
        return gaps
    if repo is None:
        return ["the folder the phase ran in is no git work tree, so the phase's end cannot be read"]

    check = last_phase_check(segment)
    base, problem = phase_base(repo, segment, check)
    if problem:
        return [problem]
    if segment.phase is not None and (gaps := plan_gaps(segment)):
        return gaps
    tests = source_paths.changed_test_paths(repo, base)
    if tests is None:
        return [f"the changed tests against {base} cannot be listed"]
    if tests and not after(segment.test_report_lines, segment.coder_line):
        return [f"tests changed ({', '.join(tests[:3])}) and no test-reviewer report came back after the coder"]
    return []


def review_gaps(fork_review):
    """What keeps the code-fork's phases from counting as reviewed; empty when every phase is."""
    *earlier, last = fork_review.segments
    if not all(segment_reviewed(segment) for segment in earlier):
        return ["an earlier phase of this run has no review after its coder"]
    return last_segment_gaps(last)


def transcript_path_of(hook):
    """The code-fork's transcript path from the event, None when the event names no way to find it."""
    names_agent_path = hook.get("agent_transcript_path")
    names_session_path = hook.get("transcript_path") and hook.get("agent_id")
    if not names_agent_path and not names_session_path:
        return None
    return script_utils.agent_transcript_path(hook)


def code_fork_transcript(hook):
    """The transcript path of the hook's agent when it is a code-fork and the file exists, else None."""
    transcript_path = transcript_path_of(hook)
    if transcript_path is None or not os.path.isfile(transcript_path):
        return None

    agent_type = hook.get("agent_type") or loop_transcript.agent_meta(transcript_path).get("agentType")
    if agent_type != FORK_AGENT_TYPE:
        return None
    return transcript_path


def read_hook_fork(hook):
    """The HookFork of the hook's agent when it is a code-fork whose transcript exists, else None. The transcript is
    read once per process: a read that raised OSError raises the same error on each later call."""
    transcript_path = code_fork_transcript(hook)
    if transcript_path is None:
        return None

    if transcript_path not in HOOK_FORK_READS:
        try:
            HOOK_FORK_READS[transcript_path] = read_fork_review(transcript_path)
        except OSError as error:
            HOOK_FORK_READS[transcript_path] = error
    result = HOOK_FORK_READS[transcript_path]
    if isinstance(result, OSError):
        raise result
    return HookFork(transcript_path, result)


def missing_review_reason(hook):
    """REASON and what is missing when the hook's agent is a code-fork that dispatched a coder for a phase and shows
    neither a finished review of it nor an incomplete stop, else None. It does not check the event name."""
    try:
        fork = read_hook_fork(hook)
    except OSError as error:
        print(f"fork-review: cannot read {transcript_path_of(hook)}: {error}", file=sys.stderr)
        return None
    if fork is None or not fork.review.is_code_run:
        return None
    gaps = review_gaps(fork.review)
    if not gaps:
        return None
    return f"{REASON} Missing: {'; '.join(gaps)}."
