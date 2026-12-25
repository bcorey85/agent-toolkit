"""The `manage.py test` run of a check command: the folder it runs in, its options and its labels."""

import os
import pathlib
from typing import NamedTuple

import bash_ast
import check_runners
import check_scope
import coder_gate_commands
import launched_command

# A value read as a label would make two different selections look alike.
_DJANGO_COVER_VALUE_OPTIONS = check_scope.MANAGE_TEST_VALUE_OPTIONS | {"-k", "--database", "--durations"}


def _launched_words(words):
    """The words from the program on, after wrappers and runner launchers (`npx`, a package manager's exec)."""
    tail = launched_command.command_after_wrappers(words)
    _, bare = check_scope.package_folder_split(tail)
    launched = check_scope.launched_runner(bare)
    return launched if launched and launched != bare else tail


def _manage_test_script(program_words):
    """(the manage.py word, the count of words up to and with `test`) of a `manage.py test` call, else None."""
    program = os.path.basename(program_words[0]) if program_words else ""
    start = 1 if check_scope.PYTHON_PROGRAM.fullmatch(program) else 0
    call = program_words[start : start + 2]
    if len(call) < 2 or os.path.basename(call[0]) != "manage.py" or call[1] != "test":
        return None
    return call[0], start + 2


def runner_statement(parsed):
    """The command's one statement, or the one after its leading `cd ... &&` or `cd ...;`, else None."""
    statements = parsed.statements
    if len(statements) == 2 and list(statements[0].all_words[:1]) == ["cd"] and statements[1].operator in ("&&", ";"):
        statements = statements[1:]
    if len(statements) != 1 or statements[0].compound:
        return None
    return statements[0]


class DjangoRun(NamedTuple):
    """One `manage.py test` run. `prefix` is every word up to `test`; `options` every later word but the labels."""

    run_folder: pathlib.Path
    project_folder: pathlib.Path
    prefix: tuple
    options: tuple
    labels: tuple


def read_django_run(command, repo):
    """The DjangoRun of the command, or None when it is not one plain `manage.py test` step."""
    parsed = bash_ast.read_command(command)
    statement = runner_statement(parsed) if parsed.readable else None
    if statement is None or statement.background or statement.negated:
        return None
    words = list(statement.all_words)
    # An expansion can give two equal commands different words.
    if any(mark in word for word in words for mark in "$`*?{"):
        return None

    program_words = _launched_words(words)
    manage_test = _manage_test_script(program_words)
    if manage_test is None:
        return None
    manage_script, call_length = manage_test

    first_argument = len(words) - len(program_words) + call_length
    arguments = words[first_argument:]
    labels = set(check_runners.django_label_positions(arguments, _DJANGO_COVER_VALUE_OPTIONS))
    run_folder = pathlib.Path(coder_gate_commands.command_directory(command, str(repo)))
    return DjangoRun(
        run_folder.resolve(),
        (run_folder / manage_script).parent.resolve(),
        tuple(words[:first_argument]),
        tuple(word for index, word in enumerate(arguments) if index not in labels),
        tuple(word for index, word in enumerate(arguments) if index in labels),
    )
