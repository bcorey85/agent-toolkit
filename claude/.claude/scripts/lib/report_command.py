"""What a test command needs so its failures can be read test by test: its runner, the folder the runner starts in,
and the settings that make it write a report."""

import os
import pathlib
import shlex
from typing import NamedTuple

import bash_ast
import check_scope
import coder_gate_commands
from check_runners import step_runs_unittest_format

UNITTEST = "unittest"
PYTEST = "pytest"
PYTEST_REPORT_FLAGS = "-vvvv --tb=short"
JOINING_OPERATORS = frozenset({"", "&&"})


class ReportCommand(NamedTuple):
    """`folder` is relative to the repo. `problem` says why the command cannot be compared, else it is empty."""

    command: str
    env: dict
    runner: str
    folder: str
    problem: str


def report_command(repo, command, env, report_file):
    """How to run `command` so that its failures land in `report_file` (unittest and Django print theirs), or None when
    the command runs no test."""
    parsed = bash_ast.read_command(command)
    if not parsed.readable:
        return _refused(command, env, "the command cannot be read")

    steps = check_scope.step_words_after_wrappers(command)
    named_tests = check_scope.test_steps(command)
    tests = [words for words in steps if words in named_tests or step_runs_unittest_format(words)]
    if not tests:
        return None

    joins_otherwise = any(
        statement.operator not in JOINING_OPERATORS or statement.background or statement.negated or statement.compound
        for statement in parsed.statements
    )
    if joins_otherwise:
        return _refused(command, env, "its steps do not join with `&&` alone")
    if len(tests) > 1:
        return _refused(command, env, "it holds more than one test step")
    if steps[-1] != tests[0]:
        later = shlex.join(steps[steps.index(tests[0]) + 1])
        return _refused(command, env, f"the step `{later}` follows the tests, and its result is not compared")

    root = pathlib.Path(repo).resolve()
    directory = coder_gate_commands.command_directory(command, str(root))
    folder = os.path.relpath(directory, root)
    if step_runs_unittest_format(tests[0]):
        return ReportCommand(command, env, UNITTEST, folder, "")
    if check_scope.pytest_invocation(tests[0]):
        report_flag = shlex.quote(f"--junitxml={report_file}")
        addopts = f"{env.get('PYTEST_ADDOPTS', '')} {PYTEST_REPORT_FLAGS} {report_flag}".strip()
        return ReportCommand(command, {**env, "PYTEST_ADDOPTS": addopts}, PYTEST, folder, "")
    return _refused(command, env, "only unittest, Django and pytest runs can be compared")


def _refused(command, env, problem):
    return ReportCommand(command, env, "", "", problem)
