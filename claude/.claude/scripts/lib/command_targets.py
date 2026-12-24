"""The target words of a check command (files, folders, node ids and dotted test labels): which words they are, the
command without the deleted or named ones, and the command with others in their place."""

import os
import pathlib
import shlex
from typing import NamedTuple

import bash_ast
import check_runners
import check_scope
import coder_gate_commands
import command_words
import launched_command

_PATH_VALUE_OPTIONS = frozenset(
    {"-c", "--config", "-k", "-m", "--ignore-path", "--ignore-pattern", "--settings", "--exclude"}
)
# A value read as a label would make two different selections look alike.
_DJANGO_COVER_VALUE_OPTIONS = check_scope.MANAGE_TEST_VALUE_OPTIONS | {"-k", "--database", "--durations"}


def _runner_prefix(words):
    """(start index of runner in `words`, runner words) after wrappers and runner launchers (`npx`, a package
    manager's exec), or (start, None) for `<pkg-manager> test [--] ...`."""
    tail = launched_command.command_after_wrappers(words)
    if not tail:
        return None
    offset = len(words) - len(tail)
    _, bare = check_scope.package_folder_split(tail)
    launched = check_scope.launched_runner(bare)
    if launched and launched != bare:
        return len(words) - len(launched), launched
    if bare and os.path.basename(bare[0]) in check_scope.PACKAGE_MANAGERS and bare[1:2] == ["test"]:
        arg_start = len(words) - len(bare) + 2
        if words[arg_start : arg_start + 1] == ["--"]:
            arg_start += 1
        return arg_start, None
    return offset, tail


def _target_arg_context(words, repo, cwd):
    """(index of first target arg, target mode, base dir for target lookup) for a simple command, else None."""
    prefix = _runner_prefix(words)
    if prefix is None:
        return None
    runner_start, runner = prefix
    if runner is None:
        return runner_start, "path", cwd

    program = os.path.basename(runner[0])
    is_python = bool(check_scope.PYTHON_PROGRAM.fullmatch(program))
    if len(runner) >= 3 and is_python and os.path.basename(runner[1]) == "manage.py" and runner[2] == "test":
        return runner_start + 3, "django", (cwd / runner[1]).parent
    if len(runner) >= 2 and program == "manage.py" and runner[1] == "test":
        return runner_start + 2, "django", (cwd / runner[0]).parent
    if len(runner) >= 2 and is_python and os.path.basename(runner[1]) == check_scope.TEST_RUNNER_SCRIPT:
        return runner_start + 2, "parallel_tests", repo / "tests/scripts"
    if len(runner) >= 3 and is_python and runner[1] == "-m":
        skip = 4 if runner[2:4] == ["ruff", "check"] else 3
        return runner_start + skip, "path", cwd
    if len(runner) >= 2 and program in launched_command.SHELL_INTERPRETERS:
        return runner_start + 2, "path", cwd
    if [program, *runner[1:2]] in (["vitest", "run"], ["ruff", "check"]):
        return runner_start + 2, "path", cwd
    return runner_start + 1, "path", cwd


def _value_options(mode):
    return check_scope.MANAGE_TEST_VALUE_OPTIONS if mode == "django" else _PATH_VALUE_OPTIONS


def _target_path(word, mode, target_dir):
    if mode == "django":
        return target_dir / (word.replace(".", "/") + ".py")
    if mode == "parallel_tests":
        return target_dir / word
    return target_dir / word.partition("::")[0]


def strip_deleted_from_statement(repo, cwd, words, deleted):
    """(the positions in `words` of the targets in `deleted`, whether the whole command must be dropped)."""
    context = _target_arg_context(words, repo, cwd)
    if context is None:
        return [], False
    arg_start, mode, target_dir = context
    value_options = _value_options(mode)
    removed = []
    remaining_targets = 0
    skip_value = False
    for position, word in enumerate(words[arg_start:], arg_start):
        if skip_value:
            skip_value = False
            continue
        if word.startswith("-"):
            skip_value = word in value_options
            continue
        candidate = _target_path(word, mode, target_dir)
        if candidate.resolve() in deleted:
            removed.append(position)
            continue
        if candidate.is_file() or candidate.is_dir():
            remaining_targets += 1
    return removed, bool(removed) and remaining_targets == 0


def without_files(command, repo, files):
    """The command without its target words that name one of `files` (resolved paths): as it is when it names none,
    None when no target is left."""
    parsed = bash_ast.read_command(command)
    statement = runner_statement(parsed) if parsed.readable else None
    if statement is None:
        return command

    cwd = pathlib.Path(coder_gate_commands.command_directory(command, str(repo)))
    words = list(statement.all_words)
    removed, drop = strip_deleted_from_statement(repo, cwd, words, files)
    if drop:
        return None
    if not removed:
        return command

    nodes = [statement.word_nodes[position - len(statement.assignments)] for position in removed]
    spans = [_cut_span(parsed.text, node) for node in nodes]
    return _spliced(parsed.text, spans, "")


def _names_existing_target(word, target_dir):
    """Whether the word names a file or folder, or is a dotted label of a module or package."""
    if (target_dir / word.partition("::")[0]).exists():
        return True
    parts = word.split(".")
    if not all(part.isidentifier() for part in parts):
        return False
    if target_dir.joinpath(*parts).is_dir():
        return True
    module_names = ["/".join(parts[:end]) + ".py" for end in range(1, len(parts) + 1)]
    return any((target_dir / name).is_file() for name in module_names)


def runner_statement(parsed):
    """The command's one statement, or the one after its leading `cd ... &&` or `cd ...;`, else None."""
    statements = parsed.statements
    if len(statements) == 2 and list(statements[0].all_words[:1]) == ["cd"] and statements[1].operator in ("&&", ";"):
        statements = statements[1:]
    if len(statements) != 1 or statements[0].compound:
        return None
    return statements[0]


def _cut_span(text, node):
    """The byte span that cuts the word of `node` out of `text`, with the blanks before it, so a person can type the
    command back as printed. A newline stays: a backslash before it joins two lines. An escaped blank stays, and one
    blank stays when the word touches what follows (`2 gone.py>out` must not become `2>out`)."""
    encoded = text.encode()
    start = len(encoded[: node.start].rstrip(b" \t"))
    backslashes = start - len(encoded[:start].rstrip(b"\\"))
    start += backslashes % 2
    if encoded[node.end : node.end + 1] not in (b"", b" ", b"\t", b"\n"):
        start = min(start + 1, node.start)
    return start, node.end


def _spliced(text, spans, replacement):
    """`text` with `replacement` in the place of the first (start, end) byte span and the other spans cut out. An
    empty span inserts."""
    encoded = text.encode()
    pieces = []
    end_of_last = 0
    for index, (start, end) in enumerate(spans):
        pieces.append(encoded[end_of_last:start])
        if index == 0:
            pieces.append(replacement.encode())
        end_of_last = end
    pieces.append(encoded[end_of_last:])
    return b"".join(pieces).decode()


class CommandTargets(NamedTuple):
    """The parts of a command with one runner step. `folder` is the one its targets are read from."""

    program: str
    arguments: list
    targets: list
    folder: pathlib.Path


class _RunnerStep(NamedTuple):
    text: str
    statement: object
    words: list
    arg_start: int
    mode: str
    target_dir: pathlib.Path


def _runner_step(command, repo):
    """The command's one runner step and where its targets start, or None when it has no such step."""
    parsed = bash_ast.read_command(command)
    statement = runner_statement(parsed) if parsed.readable else None
    if statement is None:
        return None

    words = list(statement.all_words)
    cwd = pathlib.Path(coder_gate_commands.command_directory(command, str(repo)))
    context = _target_arg_context(words, pathlib.Path(repo), cwd)
    if context is None:
        return None
    return _RunnerStep(parsed.text, statement, words, *context)


class DjangoRun(NamedTuple):
    """One `manage.py test` run. `prefix` is every word up to `test`; `options` every later word but the labels."""

    run_folder: pathlib.Path
    project_folder: pathlib.Path
    prefix: tuple
    options: tuple
    labels: tuple


def read_django_run(command, repo):
    """The DjangoRun of the command, or None when it is not one plain `manage.py test` step."""
    step = _runner_step(command, repo)
    if step is None or step.mode != "django":
        return None
    statement, words = step.statement, step.words
    # An expansion can give two equal commands different words.
    expands = any(mark in word for word in words for mark in "$`*?{")
    if expands or statement.background or statement.negated:
        return None

    arguments = words[step.arg_start :]
    labels = set(check_runners.django_label_positions(arguments, _DJANGO_COVER_VALUE_OPTIONS))
    run_folder = pathlib.Path(coder_gate_commands.command_directory(command, str(repo)))
    return DjangoRun(
        run_folder.resolve(),
        step.target_dir.resolve(),
        tuple(words[: step.arg_start]),
        tuple(word for index, word in enumerate(arguments) if index not in labels),
        tuple(word for index, word in enumerate(arguments) if index in labels),
    )


def with_django_labels(command, repo, labels):
    """The `manage.py test` command with `labels` in the place of its own, or None when it has no label to replace."""
    step = _runner_step(command, repo)
    if step is None or step.mode != "django":
        return None
    arguments = step.words[step.arg_start :]
    positions = sorted(check_runners.django_label_positions(arguments, _DJANGO_COVER_VALUE_OPTIONS))
    if not positions:
        return None

    statement = step.statement
    first = step.arg_start - len(statement.assignments)
    nodes = [statement.word_nodes[first + position] for position in positions]
    spans = [(nodes[0].start, nodes[0].end)]
    spans += [_cut_span(step.text, node) for node in nodes[1:]]
    return _spliced(step.text, spans, shlex.join(labels))


def django_verbosity(options):
    """The verbosity the options of `manage.py test` set, or None."""
    for index, word in enumerate(options):
        if word in ("-v", "--verbosity"):
            return "".join(options[index + 1 : index + 2])
        if word.startswith("--verbosity="):
            return word.partition("=")[2]
        if word.startswith("-v"):
            return word[2:]
    return None


def with_django_verbosity(command, repo):
    """The `manage.py test` command made to name each test it runs, or as it is when it sets a verbosity."""
    step = _runner_step(command, repo)
    if step is None or step.mode != "django":
        return command
    if django_verbosity(step.words[step.arg_start :]) is not None:
        return command

    statement = step.statement
    end = statement.word_nodes[step.arg_start - 1 - len(statement.assignments)].end
    return _spliced(step.text, [(end, end)], " -v 2")


def read_targets(command, repo, value_options):
    """The CommandTargets of the command, or None when it has no single runner step."""
    step = _runner_step(command, repo)
    if step is None:
        return None
    words, arg_start = step.words, step.arg_start
    named_by = arg_start - 2 if words[arg_start - 1] == "check" else arg_start - 1
    arguments = words[arg_start:]
    operands = command_words.operand_positions(arguments, lambda word: word in value_options)
    targets = [arguments[position] for position in operands]
    return CommandTargets(os.path.basename(words[named_by]), arguments, targets, step.target_dir)


def replace_targets(command, repo, targets, value_options=None):
    """The command with `targets` in the place of its own target words; its `cd`, wrapper and options stay. None when
    the command has no single runner step, or a word it would replace names no existing file, folder or label.
    `value_options` are the program's options that take a value; given, a replaced word is not checked."""
    step = _runner_step(command, repo)
    if step is None:
        return None
    text, statement, words, arg_start, mode, target_dir = step
    checks_words = value_options is None
    if checks_words:
        value_options = _value_options(mode)
    operands = command_words.operand_positions(words[arg_start:], lambda word: word in value_options)
    positions = [arg_start + operand for operand in operands]
    if checks_words and not all(_names_existing_target(words[position], target_dir) for position in positions):
        return None

    replacement = shlex.join(targets)
    nodes = [statement.word_nodes[position - len(statement.assignments)] for position in positions]
    spans = [(node.start, node.end) for node in nodes]
    if not spans:
        last_end = statement.word_nodes[-1].end
        spans = [(last_end, last_end)]
        replacement = " " + replacement
    return _spliced(text, spans, replacement)
