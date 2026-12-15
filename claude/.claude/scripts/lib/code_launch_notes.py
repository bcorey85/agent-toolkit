"""code_launch_notes.py: the run notes of a /code launch, read from the calling session's own record of its args.

A /code fork must never retype a run note: the model rewrites whitespace and quotes. The fork's Bash env carries
CLAUDE_CODE_SESSION_ID equal to the id of the CALLING interactive session (the fork is a subagent in the same process),
and that session's transcript already holds the launch before the fork runs: a `code` or `claude:code` Skill tool_use
whose `args` are the caller's bytes, or, for a typed `/code`, a user record with `<command-name>` and
`<command-args>`. The newest of the two kinds, by position in the file, is this run's launch.

The notes span follows the /code skill's run-notes rule: leading `+` words, the `resume` word, the first operand
(plan path, repo dir or ticket id) and a phase number right after a plan path are dropped; the rest is kept byte-exact.

The launch belongs to the repo when its first operand is an absolute path inside the repo; with no absolute operand,
when the launch record's cwd is inside the repo. Anything else is refused, never guessed."""

import os
import pathlib
import re
from typing import NamedTuple

import session_registry
import transcript_lines
from code_fork_runs import CODE_SKILLS, PLAN_SUFFIX, RESUME_WORD, is_code_skill
from script_utils import block_input, record_blocks

COMMAND_NAME = re.compile(r"<command-name>/?([^<\s]+)</command-name>")
COMMAND_ARGS = re.compile(r"<command-args>(.*)</command-args>", re.DOTALL)
PHASE_NUMBER = re.compile(r"\d+[A-Za-z]?")
WORD = re.compile(r"\S+")


class LaunchNotesError(ValueError):
    """The launch of this run, or its notes, cannot be read; the message says why."""


class Launch(NamedTuple):
    args: str
    cwd: str | None
    end: int


class ArgsParts(NamedTuple):
    operand: str | None
    notes: str


def split_launch_args(args):
    """The first operand of a code launch's args and the byte-exact notes that follow it."""
    words = list(WORD.finditer(args))
    resume_seen = False
    index = 0
    while index < len(words):
        word = words[index].group()
        if word.startswith("+"):
            index += 1
            continue
        if word == RESUME_WORD and not resume_seen:
            resume_seen = True
            index += 1
            continue
        break
    if index >= len(words):
        return ArgsParts(None, "")

    operand = words[index].group()
    notes_start = words[index].end()
    next_index = index + 1
    is_plan = operand.rstrip(".").endswith(PLAN_SUFFIX)
    if is_plan and next_index < len(words) and PHASE_NUMBER.fullmatch(words[next_index].group()):
        notes_start = words[next_index].end()
    return ArgsParts(operand, args[notes_start:].lstrip())


def skill_launches(mapped):
    """A Launch for each `code` Skill tool_use, newest first."""
    for found in transcript_lines.records_backward(mapped, b'"Skill"'):
        record = found.record
        if record.get("type") != "assistant":
            continue
        for block in reversed(record_blocks(record, "tool_use")):
            tool_input = block_input(block)
            if block.get("name") != "Skill" or not is_code_skill(tool_input.get("skill")):
                continue
            args = tool_input.get("args")
            if isinstance(args, str):
                yield Launch(args, record.get("cwd"), found.end)


def message_text(record):
    message = record.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    texts = [block.get("text", "") for block in content if isinstance(block, dict) and block.get("type") == "text"]
    return "\n".join(texts)


def typed_launches(mapped):
    """A Launch for each typed `/code` user message, newest first."""
    for found in transcript_lines.records_backward(mapped, b"<command-name>"):
        record = found.record
        if record.get("type") != "user":
            continue
        text = message_text(record)
        name = COMMAND_NAME.search(text)
        if name is None or name.group(1) not in CODE_SKILLS:
            continue
        args = COMMAND_ARGS.search(text)
        yield Launch(args.group(1) if args else "", record.get("cwd"), found.end)


def newest_launch(transcript):
    """The newest `code` launch of the transcript, by position; None when it holds none."""
    with transcript_lines.mapped_file(transcript) as mapped:
        skill = next(skill_launches(mapped), None)
        typed = next(typed_launches(mapped), None)
    launches = [launch for launch in (skill, typed) if launch is not None]
    if not launches:
        return None
    return max(launches, key=lambda launch: launch.end)


def inside(folder, target):
    return pathlib.Path(target) == pathlib.Path(folder) or pathlib.Path(folder) in pathlib.Path(target).parents


def launch_belongs_to(launch, operand, repo):
    """True when the launch's absolute operand, else its cwd, is inside the repo."""
    root = os.path.realpath(repo)
    if operand is not None and os.path.isabs(os.path.expanduser(operand)):
        operand_path = os.path.expanduser(operand)
        if operand_path.endswith(PLAN_SUFFIX + "."):
            operand_path = operand_path[:-1]
        return inside(root, os.path.realpath(operand_path))
    if not isinstance(launch.cwd, str) or not launch.cwd:
        return False
    return inside(root, os.path.realpath(launch.cwd))


def notes_from_launch(session_id, repo):
    """The run notes of the calling session's newest /code launch, byte-exact; "" when the launch has none. Raises
    LaunchNotesError when the session id, its transcript or its launch is missing, or the launch is not this repo's."""
    if not session_id:
        raise LaunchNotesError("CLAUDE_CODE_SESSION_ID is not set, so the calling session's launch cannot be found")
    transcript = session_registry.session_transcript(session_id)
    if transcript is None:
        raise LaunchNotesError(f"no transcript for session {session_id} under the Claude projects folder")
    launch = newest_launch(transcript)
    if launch is None:
        raise LaunchNotesError(f"{transcript} holds no /code launch")
    parts = split_launch_args(launch.args)
    if not launch_belongs_to(launch, parts.operand, repo):
        raise LaunchNotesError(f"the newest /code launch in {transcript} is not for {repo}")
    return parts.notes
