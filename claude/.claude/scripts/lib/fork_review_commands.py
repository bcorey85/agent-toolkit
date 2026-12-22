"""fork_review_commands.py: bash command and stop-file parsing for code-fork transcripts.

Parses code-fork Bash calls (`phase_start.py`, `plan_edit.py`, `full_check.py --targeted`, `review_driver.py`,
`code_wait.py review` and `code_wait.py check`) with `cd` directory tracking and shell-assignment expansion, and
classifies incomplete-stop Write calls to `<run folder>/stop.md`. Consumed by `lib/fork_review_transcript.py` and
`lib/fork_review.py`."""

import dataclasses
import os
import pathlib
import re

from bash_ast import read_command, unquote_word
from code_run_names import (
    FULL_CHECK_SCRIPT,
    PHASE_START_SCRIPT,
    PLAN_EDIT_SCRIPT,
    REVIEW_DRIVER_SCRIPT,
    RUN_FOLDER_NAME,
    TARGETED_FLAG,
    WAIT_CHECK_VERB,
    WAIT_REVIEW_VERB,
    WAIT_SCRIPT,
    check_start,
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

RUNTIME_VALUE = "\0"
TARGETED_VALUE_OPTIONS = frozenset({"--base", "--log", "--plan", "--phase", "--timeout", "--ci-gate"})

# The opening line of the /code phase-complete block (skills/code/phase-end-block.md).
PHASE_COMPLETE = re.compile(r"\A\s*(Phase \S+ complete\b|All phases complete\b)")
RESUME_LINE = re.compile(r"^To go on:\s*\S", re.M)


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
    # A `code_wait.py check` call: `bare` only waits, `joined` started nothing because the check already ran.
    waited: bool = False
    bare: bool = False
    joined: bool = False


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
                is_targeted = script_name == FULL_CHECK_SCRIPT and TARGETED_FLAG in arguments
                is_waited = script_name == WAIT_SCRIPT and arguments[:1] == [WAIT_CHECK_VERB]
                if script_name == PHASE_START_SCRIPT or is_targeted or is_waited:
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


def waited_check_call(line, words, folder, timestamp):
    """The TargetedCheck of a `code_wait.py check` call, from the words after the script. A bare call names only its
    repo. The plan and log resolve against the call's folder, as code_wait.py resolves them."""
    repo = call_path(folder, words[1]) if len(words) > 1 else None
    start = check_start(words[1:])
    if start is None:
        return TargetedCheck(line, None, repo, None, None, None, timestamp, waited=True, bare=True)
    _restart, flags = start
    plan = option_value(flags, "--plan")
    log = option_value(flags, "--log")
    return TargetedCheck(
        line=line,
        base=option_value(flags, "--base"),
        repo=repo,
        plan=call_path(folder, plan),
        phase=option_value(flags, "--phase"),
        log=call_path(folder, log),
        started=timestamp,
        waited=True,
    )


# The closing quote of a quoted script path may sit between the script and its verb.
UNREAD_CHECK_CALL = re.compile(rf"{re.escape(WAIT_SCRIPT)}[\"']?\s+{WAIT_CHECK_VERB}\b")


def names_unread_script_call(command):
    """Whether the command text cannot be read as bash and names a script whose calls place the phase (its start, its
    tick, its targeted check, waited on or not). Such a call gives `placed_script_calls` nothing, so the phase's end
    is unknown."""
    if read_command(command).readable:
        return False
    placing_scripts = (PHASE_START_SCRIPT, PLAN_EDIT_SCRIPT, FULL_CHECK_SCRIPT)
    return any(script in command for script in placing_scripts) or bool(UNREAD_CHECK_CALL.search(command))
