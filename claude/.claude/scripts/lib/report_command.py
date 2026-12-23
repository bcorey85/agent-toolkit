"""What a test command needs so its failures can be read test by test: its runner, the folder the runner starts in,
and the settings that make it write a report."""

import os
import pathlib
import shlex
from typing import NamedTuple

import bash_ast
import check_scope
import coder_gate_commands
import package_scripts
from check_runners import step_runs_unittest_format

UNITTEST = "unittest"
PYTEST = "pytest"
VITEST = "vitest"
JEST = "jest"
PYTEST_REPORT_FLAGS = "-vvvv --tb=short"
JS_REPORT_FLAGS = {
    VITEST: ("--reporter=default", "--reporter=junit", "--outputFile.junit={report_file}"),
    JEST: ("--json", "--outputFile={report_file}"),
}
JOINING_OPERATORS = frozenset({"", "&&"})
MAX_SCRIPT_DEPTH = 5
NOT_JOINED = "its steps do not join with `&&` alone"


class ReportSupport(NamedTuple):
    """Whether the failures of a test command can be read test by test. `folder` is relative to the repo. `problem` says
    why the command cannot be compared, else it is empty. `separators` counts the `--` an added flag needs."""

    runner: str
    folder: str
    problem: str
    separators: int = 0

    @property
    def adds_flags(self):
        return self.runner == PYTEST or self.runner in JS_REPORT_FLAGS


class ReportCommand(NamedTuple):
    """`folder` and `problem` are as in ReportSupport. `adds_flags` says whether `command` or `env` carries added report
    flags."""

    command: str
    env: dict
    runner: str
    folder: str
    problem: str
    adds_flags: bool


class _Step(NamedTuple):
    """A step that runs no further package script. `separators` counts the npm steps on the way down to it that need a
    `--` before an added flag reaches it."""

    words: list
    folder: pathlib.Path
    separators: int


class _NotComparableError(Exception):
    pass


def report_command(repo, command, env, report_file):
    """How to run `command` so that its failures land in `report_file` (unittest and Django print theirs), or None when
    the command runs no test."""
    support = report_support(repo, command)
    if support is None:
        return None

    run_command, run_env = command, env
    if support.runner == PYTEST:
        report_flag = shlex.quote(f"--junitxml={report_file}")
        addopts = f"{env.get('PYTEST_ADDOPTS', '')} {PYTEST_REPORT_FLAGS} {report_flag}".strip()
        run_env = {**env, "PYTEST_ADDOPTS": addopts}
    elif support.runner in JS_REPORT_FLAGS:
        flags = [flag.format(report_file=report_file) for flag in JS_REPORT_FLAGS[support.runner]]
        run_command = " ".join([command, *["--"] * support.separators, shlex.join(flags)])
    return ReportCommand(run_command, run_env, support.runner, support.folder, support.problem, support.adds_flags)


def report_support(repo, command):
    """The ReportSupport of `command`, or None when it runs no test."""
    parsed = bash_ast.read_command(command)
    if not parsed.readable:
        return _refused("the command cannot be read")

    steps = check_scope.step_words_after_wrappers(command)
    named_tests = check_scope.test_steps(command)
    tests = [words for words in steps if words in named_tests or step_runs_unittest_format(words)]
    if not tests:
        return None

    if _joins_otherwise(parsed):
        return _refused(NOT_JOINED)
    if len(tests) > 1:
        return _refused("it holds more than one test step")
    if steps[-1] != tests[0]:
        later = shlex.join(steps[steps.index(tests[0]) + 1])
        return _refused(_follows_tests(later))

    root = pathlib.Path(repo).resolve()
    directory = coder_gate_commands.command_directory(command, str(root))
    folder = os.path.relpath(directory, root)
    if step_runs_unittest_format(tests[0]):
        return ReportSupport(UNITTEST, folder, "")
    if check_scope.pytest_invocation(tests[0]):
        return ReportSupport(PYTEST, folder, "")
    try:
        return _js_report_support(root, command)
    except _NotComparableError as refusal:
        return _refused(str(refusal))


def _refused(problem):
    return ReportSupport("", "", problem)


def _joins_otherwise(parsed):
    return any(
        statement.operator not in JOINING_OPERATORS or statement.background or statement.negated or statement.compound
        for statement in parsed.statements
    )


def _follows_tests(later):
    return f"the step `{later}` follows the tests, and its result is not compared"


def _js_report_support(root, command):
    """The ReportSupport of a command that ends in vitest or jest, directly or through package scripts.
    _NotComparableError says why it is not one."""
    steps = _command_steps(command, root, separators=0, depth=0)
    test_positions = [index for index, step in enumerate(steps) if _is_test_step(step)]
    if len(test_positions) > 1:
        raise _NotComparableError("it holds more than one test step")
    if test_positions and test_positions[0] != len(steps) - 1:
        later = shlex.join(steps[test_positions[0] + 1].words)
        raise _NotComparableError(_follows_tests(later))

    last = steps[-1]
    runner = _program(last.words)
    if runner not in JS_REPORT_FLAGS:
        raise _NotComparableError(
            f"only unittest, Django, pytest, vitest and jest runs can be compared, not `{runner}`"
        )

    folder = os.path.relpath(last.folder, root)
    return ReportSupport(runner, folder, "", last.separators)


def _program(words):
    runner_words = check_scope.launched_runner(words)
    return os.path.basename(runner_words[0]) if runner_words else ""


def _is_test_step(step):
    return _program(step.words) in JS_REPORT_FLAGS or bool(check_scope.test_steps(shlex.join(step.words)))


def _command_steps(command, current_folder, separators, depth):
    """The steps that `command`, started in `current_folder`, runs in order, each package script replaced by its own
    `pre`, body and `post` steps."""
    parsed = bash_ast.read_command(command)
    if not parsed.readable:
        raise _NotComparableError(f"`{command}` cannot be read")
    if _joins_otherwise(parsed):
        raise _NotComparableError(NOT_JOINED)

    words_by_step = check_scope.step_words_after_wrappers(command)
    if not words_by_step:
        return []
    directory = coder_gate_commands.command_directory(command, str(current_folder))
    # command_directory has applied a folder flag of the first step, and that flag moves no later step.
    first_flag_folder, _ = check_scope.package_command_folder(words_by_step[0])
    base_folder = current_folder if first_flag_folder else pathlib.Path(directory)

    steps = []
    for words in words_by_step:
        flag_folder, bare_words = check_scope.package_command_folder(words)
        folder = base_folder / flag_folder if flag_folder else base_folder
        steps.extend(_followed_steps(bare_words, folder, separators, depth))
    return steps


def _followed_steps(words, folder, separators, depth):
    """The steps one command's words run: themselves, or those of the package script they name."""
    found = package_scripts.command_call(words)
    if found.selected:
        raise _NotComparableError(f"`{shlex.join(words)}` picks a workspace")
    call = found.call
    if call is None:
        return [_Step(words, folder, separators)]

    if depth == MAX_SCRIPT_DEPTH:
        raise _NotComparableError(f"its package scripts nest more than {MAX_SCRIPT_DEPTH} deep")
    try:
        script = package_scripts.read_script(folder / (call.folder or "."), call)
    except (OSError, ValueError) as error:
        raise _NotComparableError(f"the script `{call.name}` cannot be read: {error}") from error
    if script is None:
        # `yarn run vitest` with no script of that name runs the program.
        if check_scope.package_exec_runner(words) is not None:
            return [_Step(words, folder, separators)]
        raise _NotComparableError(f"there is no script `{call.name}` to read")

    # npm keeps an added flag for itself unless a `--` precedes it; the other package managers pass it on.
    if os.path.basename(words[0]) == "npm" and "--" not in words:
        separators += 1
    steps = []
    for script_command in script.commands:
        steps.extend(_command_steps(script_command, script.folder, separators, depth + 1))
    return steps
