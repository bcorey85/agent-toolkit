"""fork_review_commands.py: bash command and stop-file parsing for code-fork transcripts.

Parses code-fork Bash calls (`phase_start.py`, `plan_edit.py`, `full_check.py --targeted` and
`code_wait.py check`) with `cd` directory tracking and shell-assignment expansion, and
reads incomplete stops of `<run folder>/stop.md`, written by Write or by write_stop.py. Consumed by
`lib/fork_review_transcript.py` and `lib/fork_review.py`."""

import dataclasses
import os
import pathlib
import re
import sys

import code_run_folder
from bash_ast import read_command, unquote_word
from code_run_names import (
    FULL_CHECK_SCRIPT,
    PHASE_START_SCRIPT,
    PLAN_EDIT_SCRIPT,
    TARGETED_FLAG,
    WAIT_CHECK_VERB,
    WAIT_SCRIPT,
    check_start,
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
from full_check_receipt import TargetedCallScope, targeted_receipt_in_call
from launched_command import interpreter_family, placed_statements, toolkit_dirs, trusted_script_path
from stop_file_names import STOP_FILE
from transcript_time import epoch_of_timestamp

WRITE_STOP_SCRIPT = "write_stop.py"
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


def run_folder_stop(repo):
    """The resolved stop.md path of the run folder of `repo`, or None when there is no repo or git cannot say."""
    if not repo:
        return None
    folder = code_run_folder.phase_dir_or_none(repo)
    return (folder / STOP_FILE).resolve() if folder else None


def is_toolkit_write_stop(word):
    """Whether the script word is the toolkit's own write_stop.py, links resolved."""
    if not trusted_script_path(word):
        return False
    resolved = os.path.realpath(os.path.expanduser(word))
    for toolkit_dir in toolkit_dirs():
        helper = os.path.join(toolkit_dir, "scripts", "code", WRITE_STOP_SCRIPT)
        if resolved == os.path.realpath(helper):
            return True
    return False


def runs_write_stop(command):
    """Whether a call in `command` runs the toolkit's write_stop.py for stop.md."""
    parsed = read_command(command)
    for placed in placed_statements(parsed, "/", on_unread=lambda _reason: None):
        words = placed.words
        if interpreter_family(words[0]) == "python":
            words = words[1:]
        if words and is_toolkit_write_stop(words[0]) and words[1:] in ([], [STOP_FILE]):
            return True
    return False


def stop_text_written_in_call(stop, started, finished):
    """The text of the file `stop` when it was last written between the two transcript timestamps, else None."""
    if not isinstance(started, str) or not isinstance(finished, str):
        return None
    try:
        window = TargetedCallScope(None, None, epoch_of_timestamp(started), epoch_of_timestamp(finished), None, None)
        written = stop.stat().st_mtime
        if not targeted_receipt_in_call(window, written, written):
            return None
        return stop.read_text(encoding="utf-8")
    except (OSError, ValueError) as error:
        print(f"fork-review: cannot read the stop {stop}: {error}", file=sys.stderr)
        return None


def is_incomplete_stop_text(text):
    """Whether stop text says the phase did not end: no phase-complete opening, a reason line, and a resume line."""
    if not isinstance(text, str) or PHASE_COMPLETE.match(text):
        return False
    if not RESUME_LINE.search(text):
        return False
    reason_lines = [line for line in text.splitlines() if line.strip() and not RESUME_LINE.match(line)]
    return bool(reason_lines)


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
