"""code_fork_runs.py: owner of a session's code-fork dispatches, their plan paths, and whether a fork runs.

`code_forks` reads a session transcript for its background `code` Skill dispatches and the agent id each started.
`fork_is_running` reads the tail of a fork's own transcript. The meta file and task notifications are never read:
both can still say finished after SendMessage resumed the fork."""

import os
from typing import NamedTuple

import code_run_names
import transcript_lines
from api_error_stop import record_epoch
from loop_transcript import background_fork_id, is_interrupt
from script_utils import block_input, makes_own_calls, record_blocks

CODE_SKILLS = frozenset({"code", "claude:code"})
HANDBACK_TOOL = "SubagentHandback"
RESUME_WORD = "resume"
PLAN_SUFFIX = ".md"


def is_code_skill(skill):
    """True when a Skill call's `skill` value names the code skill, plain or namespaced."""
    return isinstance(skill, str) and skill in CODE_SKILLS


class OperandPosition(NamedTuple):
    resume: bool
    index: int | None


def find_operand(words):
    """Whether a `resume` word leads the words, and the index of the first operand after the `+` words and that
    `resume`; None when there is no operand."""
    resume = False
    for index, word in enumerate(words):
        if word.startswith("+"):
            continue
        if word == RESUME_WORD and not resume:
            resume = True
            continue
        return OperandPosition(resume, index)
    return OperandPosition(resume, None)


def plan_operand(operand):
    """The operand without its trailing dots when it names a plan file, else None."""
    stripped = operand.rstrip(".")
    if stripped.endswith(PLAN_SUFFIX):
        return stripped
    return None


class LaunchArgs(NamedTuple):
    resume: bool
    plan: str | None = None
    explicit_checkout: bool = False


def parse_launch_args(args, cwd):
    """Read the optional resume prefix, modifiers and first operand of a code Skill call."""
    if not isinstance(args, str):
        return LaunchArgs(False)
    words = args.split()
    operand = find_operand(words)
    if operand.index is None:
        return LaunchArgs(operand.resume)

    resume = operand.resume
    word = words[operand.index]
    plan_word = plan_operand(word)
    if plan_word is None:
        return LaunchArgs(resume, explicit_checkout=resume and os.path.isabs(word))

    expanded = os.path.expanduser(plan_word)
    if not os.path.isabs(expanded):
        if not isinstance(cwd, str) or not cwd:
            return LaunchArgs(resume)
        expanded = os.path.join(cwd, expanded)
    return LaunchArgs(resume, os.path.realpath(expanded))


def plan_path(args, cwd):
    """The real path of the plan named by a code dispatch, or None."""
    return parse_launch_args(args, cwd).plan


class CodeSkillCall(NamedTuple):
    found: object
    block: dict
    tool_input: dict


def code_skill_calls(found_records, newest_first=False):
    """A CodeSkillCall for each `code` Skill tool_use of the assistant records, in block order within a record
    (reversed when `newest_first`)."""
    for found in found_records:
        record = found.record
        if record.get("type") != "assistant":
            continue
        blocks = record_blocks(record, "tool_use")
        if newest_first:
            blocks = reversed(blocks)
        for block in blocks:
            tool_input = block_input(block)
            if block.get("name") != "Skill" or not is_code_skill(tool_input.get("skill")):
                continue
            yield CodeSkillCall(found, block, tool_input)


def launched_plans(mapped):
    """{Skill tool_use id: plan path} for each `code` Skill call of the transcript whose args name a plan."""
    plans = {}
    found_records = transcript_lines.records_forward(mapped, b'"Skill"')
    for call in code_skill_calls(found_records):
        plan = plan_path(call.tool_input.get("args"), call.found.record.get("cwd"))
        if plan is not None:
            plans[call.block.get("id")] = plan
    return plans


def code_forks(session_transcript):
    """[(agent id, plan path)] of the background forked runs the session's `code` dispatches started, in dispatch
    order."""
    forks = []
    with transcript_lines.mapped_file(session_transcript) as mapped:
        plans = launched_plans(mapped)
        for found in transcript_lines.records_forward(mapped, b'"forked"'):
            record = found.record
            if record.get("type") != "user":
                continue
            agent_id = background_fork_id(record.get("toolUseResult"))
            if not isinstance(agent_id, str):
                continue
            for block in record_blocks(record, "tool_result"):
                plan = plans.get(block.get("tool_use_id"))
                if plan is not None:
                    forks.append((agent_id, plan))
    return forks


def ends_turn(record):
    """True for an assistant record that calls no tool and whose stop reason is not `tool_use`: the model finished,
    or an API error record ended the run."""
    if record.get("type") != "assistant" or record_blocks(record, "tool_use"):
        return False
    message = record.get("message")
    return isinstance(message, dict) and message.get("stop_reason") != "tool_use"


def is_delivered_handback(last, older):
    """True when `last` holds a tool_result that is no error and whose call, found by reading `older` (the earlier
    records, newest first), is a SubagentHandback."""
    answered = {block.get("tool_use_id") for block in record_blocks(last, "tool_result") if not block.get("is_error")}
    if not answered:
        return False
    for found in older:
        for block in record_blocks(found.record, "tool_use"):
            if block.get("id") in answered:
                return block.get("name") == HANDBACK_TOOL
    return False


def _newest_own_record(mapped):
    found = transcript_lines.records_backward(mapped, b'"message"')
    records = (entry for entry in found if makes_own_calls(entry.record))
    return next(records, None), records


def _is_phase_start_bash_block(block):
    if block.get("name") != "Bash":
        return False
    tool_input = block_input(block)
    command = tool_input.get("command")
    return isinstance(command, str) and code_run_names.PHASE_START_SCRIPT in command


def fork_running_phase_start(fork_transcript):
    """True when the fork's newest own record is an assistant turn whose tool_use blocks are non-empty and all Bash
    calls running `phase_start.py` (so the fork is the caller itself). False when missing or otherwise."""
    try:
        with transcript_lines.mapped_file(fork_transcript) as mapped:
            newest, _records = _newest_own_record(mapped)
            if newest is None:
                return False
            last = newest.record
            if last.get("type") != "assistant":
                return False
            blocks = record_blocks(last, "tool_use")
            return bool(blocks) and all(_is_phase_start_bash_block(block) for block in blocks)
    except FileNotFoundError:
        return False


def fork_is_running(fork_transcript, process_start):
    """True when the fork's last user or assistant record shows it at work: not interrupted, not ended on a turn or
    an API error, not a delivered hand-back, and written at or after `process_start` (epoch seconds, the session
    process's start; a fork older than it died with the process). False for what cannot be told: no
    transcript, no record, no readable timestamp. Any other OSError passes through."""
    try:
        with transcript_lines.mapped_file(fork_transcript) as mapped:
            newest, records = _newest_own_record(mapped)
            if newest is None:
                return False
            last = newest.record
            if is_interrupt(last) or ends_turn(last) or is_delivered_handback(last, records):
                return False
            epoch = record_epoch(last)
            return epoch is not None and epoch >= process_start
    except FileNotFoundError:
        return False
