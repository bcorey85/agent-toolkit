"""code_launch_notes.py: the run notes of a /code launch, read from the calling session's own record of its args.

A /code fork must never retype a run note: the model rewrites whitespace and quotes. The fork's Bash env carries
CLAUDE_CODE_SESSION_ID equal to the id of the CALLING interactive session (the fork is a subagent in the same process),
and that session's transcript already holds the launch before the fork runs: a `code` or `claude:code` Skill tool_use
whose `args` are the caller's bytes, or, for a typed `/code`, a user record with `<command-name>` and
`<command-args>`. The newest of the two kinds, by position in the file, is this run's launch.

The notes span follows the /code skill's run-notes rule: leading `+` words, the `resume` word and the first operand
(plan path, repo dir or ticket id) and a phase number right after a plan path are dropped, except that a `resume` whose
operand is not an absolute path keeps that operand as the start of the notes (resume feedback); the rest is kept
byte-exact.

The launch belongs to the repo when its first operand is an absolute path inside the repo; with no absolute operand,
when the launch record's cwd is inside the repo. Anything else is refused, never guessed."""

import os
import pathlib
import re
import sys
from typing import NamedTuple

import loop_transcript
import session_registry
import transcript_lines
from code_fork_runs import CODE_SKILLS, code_skill_calls, find_operand, plan_operand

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
    position = find_operand([word.group() for word in words])
    index = position.index
    if index is None:
        return ArgsParts(None, "")

    operand = words[index].group()
    if position.resume and not os.path.isabs(os.path.expanduser(operand)):
        return ArgsParts(None, args[words[index].start() :])
    notes_start = words[index].end()
    next_index = index + 1
    is_plan = plan_operand(operand) is not None
    if is_plan and next_index < len(words) and PHASE_NUMBER.fullmatch(words[next_index].group()):
        notes_start = words[next_index].end()
    return ArgsParts(operand, args[notes_start:].lstrip())


def skill_launches(mapped):
    """A Launch for each `code` Skill tool_use, newest first."""
    found_records = transcript_lines.records_backward(mapped, b'"Skill"')
    for call in code_skill_calls(found_records, newest_first=True):
        args = call.tool_input.get("args")
        if args is None:
            args = ""
        if isinstance(args, str):
            yield Launch(args, call.found.record.get("cwd"), call.found.end)


def typed_launches(mapped):
    """A Launch for each typed `/code` user message, newest first."""
    for found in transcript_lines.records_backward(mapped, b"<command-name>"):
        record = found.record
        if record.get("type") != "user":
            continue
        text = "\n".join(loop_transcript.record_texts(record))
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


def launch_belongs_to(launch, operand, repo):
    """True when the launch's absolute operand, else its cwd, is inside the repo."""
    root = os.path.realpath(repo)
    if operand is not None and os.path.isabs(os.path.expanduser(operand)):
        plan_word = plan_operand(operand)
        if plan_word is not None:
            operand = plan_word
        operand_path = os.path.realpath(os.path.expanduser(operand))
        return pathlib.Path(operand_path).is_relative_to(root)
    if not isinstance(launch.cwd, str) or not launch.cwd:
        return False
    return pathlib.Path(os.path.realpath(launch.cwd)).is_relative_to(root)


def _is_repo_launch(launch, repo):
    parts = split_launch_args(launch.args)
    return launch_belongs_to(launch, parts.operand, repo)


def _is_fresh_repo_launch(launch, repo):
    words = launch.args.split()
    if find_operand(words).resume:
        return False
    return _is_repo_launch(launch, repo)


def _first_matching(launches, predicate):
    for launch in launches:
        if predicate(launch):
            return launch
    return None


def _newest_matching_pair(mapped, predicate):
    skill_iter = skill_launches(mapped)
    skill = _first_matching(skill_iter, predicate)
    typed_iter = typed_launches(mapped)
    typed = _first_matching(typed_iter, predicate)
    return skill, typed


def newest_launch_is_typed(transcript, repo):
    """True when the transcript's newest `code` launch belonging to `repo`, by position, is a typed `/code` user
    message."""
    with transcript_lines.mapped_file(transcript) as mapped:
        skill, typed = _newest_matching_pair(mapped, lambda launch: _is_repo_launch(launch, repo))
    return typed is not None and (skill is None or typed.end > skill.end)


def newest_fresh_launch(session_id, repo):
    """The newest non-resume `/code` launch belonging to `repo` in the calling session's transcript, by position;
    None when the session id, transcript, or matching fresh launch is absent (fail-open)."""
    if not session_id:
        return None
    transcript = session_registry.session_transcript(session_id)
    if transcript is None:
        return None
    try:
        with transcript_lines.mapped_file(transcript) as mapped:
            skill, typed = _newest_matching_pair(mapped, lambda launch: _is_fresh_repo_launch(launch, repo))
    except OSError as error:
        print(f"code_launch_notes: {transcript}: {error}", file=sys.stderr)
        return None
    launches = [launch for launch in (skill, typed) if launch is not None]
    if not launches:
        return None
    return max(launches, key=lambda launch: launch.end)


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
