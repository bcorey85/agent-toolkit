"""Reading the output of a check command (a test run, a lint, a full check): whether the environment could not run it,
and which tests failed."""

import re

import script_utils
from ansi_text import strip_ansi
from check_scope import is_readable, prints_own_runner_summary, runs_tests
from launched_command import SHELL_INTERPRETERS
from test_run_output import matches_no_test, runner_summaries

# What check_verdict returns.
PASSED = "passed"
FAILED = "failed"
FAILED_EXIT_ZERO = "failed-exit-zero"
NO_TESTS_RAN = "ran-no-tests"
NOT_RUN = "not-run"
# What a caller appends to the output of an exit-0 run that check_verdict fails.
SUMMARY_FAILURE_NOTE = "\nthe run exits 0 but its runner summary reports failures\n"
NO_TEST_MATCHED_NOTE = "\nthe run exits 0 but ran no test\n"
# A runner summary that counts failures, which an exit code of 0 contradicts.
SUMMARY_FAILURE = re.compile(
    r"\b[1-9]\d* (?:failed|failing|errors?)\b|FAILED \(|^[1-9]\d* fail$|^(?:#|\N{INFORMATION SOURCE}) fail [1-9]\d*$"
    r"|^FAIL\t",
    re.MULTILINE,
)
MAX_FAILING_TEST_LINES = 20

# A word with no `/` or `:`, which a shell looks up on PATH; a path (`./scripts/foo.sh`) that was not found is a
# cannot-start line but names no tool.
PATH_LOOKUP_NAME = r"[^\s:/]+"
# A runner's per-line labels, as in `mise run --output prefix`. Keep the diagnostic itself anchored.
TASK_LABEL = re.compile(r"^(?:\[[^\]\s]+\][ \t]+)+", re.MULTILINE)
# Runner text that means the check never ran: uv, poetry, pipenv or make could not start a program. The last form is
# systemd-run failing to start the memory-capped scope the check runs in.
RUNNER_CANNOT_START = re.compile(
    r"Failed to spawn: |Command not found: "
    r"|the command \S+ could not be found within PATH"
    rf"|g?make(?:\[\d+\])?: {PATH_LOOKUP_NAME}: No such file or directory$"
    r"|Failed to start transient scope unit: "
)
# A shell name, with an optional path.
SHELL_PROGRAM = r"(?:\S*/)?(?:" + "|".join(sorted(SHELL_INTERPRETERS)) + ")"
# A shell's top-level `command not found` line, in the forms of bash, `/bin/sh: line N:` and `sh: line N:`,
# pyenv, zsh and dash, with the program it could not find in a `tool_*` group (empty for a path or a bare
# `command not found`).
# Anchored to the start of a line and limited to shell and shim names, so a test's assertion text that quotes the
# phrase (`AssertionError: uv: command not found`) does not match. The only `: line N:` forms kept are the dry run's
# `/bin/sh: line 1: uv: command not found` and the bare `sh: line 1: tsc: command not found` that bash running as `sh`
# prints (an npm script). A repo script's line (`tests/run.sh: line 40:`, a function it does not define) and
# `bash: line 1:` (a script that runs `bash -c` prints it too) read as a failing check and name no tool.
NOT_FOUND_BRANCHES = (
    rf"^{SHELL_PROGRAM}: (?:(?:(?P<tool_shell>{PATH_LOOKUP_NAME})|\S+): )?command not found$",
    rf"^(?:/bin/)?sh: line \d+: (?:(?P<tool_sh>{PATH_LOOKUP_NAME})|\S+): command not found$",
    rf"^pyenv: (?:(?P<tool_pyenv>{PATH_LOOKUP_NAME})|\S+): command not found$",
    rf"^zsh: command not found: (?:(?P<tool_zsh>{PATH_LOOKUP_NAME})|\S+)$",
    rf"^(?:/bin/)?sh: \d+: (?:(?P<tool_dash>{PATH_LOOKUP_NAME})|.+): not found",
)
NOT_FOUND_LINE = re.compile("|".join(NOT_FOUND_BRANCHES), re.IGNORECASE | re.MULTILINE)
# NOT_FOUND_LINE, or a version manager shim (mise, asdf, pyenv) whose pinned version is missing or unset.
SHELL_OR_SHIM_CANNOT_START = re.compile(
    "|".join(NOT_FOUND_BRANCHES)
    + (
        r"|^mise ERROR (?:.*\bnot installed\b|.*not currently active|Failed to install "
        rf"|{PATH_LOOKUP_NAME} is not a valid shim\b)"
        r"|^pyenv: version `[^']*' is not installed"
        r"|^No version is set for (?:command|shim)"
        r"|^No preset version installed for command"
    ),
    re.IGNORECASE | re.MULTILINE,
)
# The lines that show the environment, not the code, stopped a run: an unset variable (`DATABASE_URL is not set`,
# prisma's `Environment variable not found: DATABASE_URL`) and a refused connection (Postgres, Node, prisma).
ENVIRONMENT_GAP_LINE = re.compile(
    r"(?:-\s+)?[A-Z][A-Z0-9_]* is not set\b|(?:error: )?Environment variable not found: [A-Z][A-Z0-9_]*"
    r"|[\w.]*Error: connection to server at .* failed: Connection refused"
    r"|(?:\w*Error: )?(?:connect )?ECONNREFUSED\b|(?:Error: (?:P1001: )?)?Can't reach database server"
)
# A run that found no test to run: vitest and jest exiting non-zero, unittest and Django output.
NO_TESTS_RAN_OUTPUT = re.compile(
    r"No test(?: file)?s found, exiting with code [1-9]|(?i:\bno tests ran\b)"
    r"|(?m:^Ran 0 tests\b)"
)
# A run that found no test and still exited 0: jest's `--passWithNoTests` line and its zero-total summary.
NO_TESTS_EXIT_ZERO = re.compile(r"No test(?: file)?s found, exiting with code 0|(?m:^Tests:\s+0 total\b)")
# The line a runner prints for one failed test: pytest `FAILED `/`ERROR ` summary lines, unittest and Django
# `FAIL: `/`ERROR: ` lines, vitest, jest and nextest `FAIL ` lines, lines that start with the multiplication sign,
# cargo's `test <name> ... FAILED` lines and a Rust test thread's panic line. unittest's final `FAILED (failures=1)`
# result line is not a test.
PANIC_LINE = re.compile(
    r"^\s*thread '[^']*'(?P<thread_id> \(\d+\))? panicked at "
    r"(?P<path>[^\s:]+)(?P<position>:\d+:\d+)?"
)
# Logger lines (`ERROR django.request ...`, `ERROR: some message`) are not failed tests: a pytest `ERROR ` line must
# name a node id or a path, and a unittest `ERROR: ` line must have the header shape `name (dotted.path)`. A logger
# never prints `FAILED ` or `FAIL: `, so those need no shape.
PYTEST_ERROR_LINE = r"ERROR (?=\S*(?:::|/|\.py))[^\s\[]+(?:\[.*\])?(?: - |$)"
UNITTEST_ERROR_HEADER = r"ERROR: [\w.]+ \([\w.]+\)"
FAILING_TEST_LINE = re.compile(
    rf"^(?:FAILED (?!\()|{PYTEST_ERROR_LINE}|{UNITTEST_ERROR_HEADER}|FAIL: |\s*FAIL\s|\s*\xd7"
    r"|\s*test \S+ \.\.\. FAILED$)"
    rf"|{PANIC_LINE.pattern}"
)


def failing_test_lines(output):
    """The lines of the output that name a failed test, without repeats, at most MAX_FAILING_TEST_LINES."""
    plain = strip_ansi(output)
    names = [line.strip() for line in plain.splitlines() if FAILING_TEST_LINE.match(line)]
    return list(dict.fromkeys(names))[:MAX_FAILING_TEST_LINES]


def reports_test_failure(plain):
    """True when ANSI-free output holds a runner summary that counts failures or a failing-test line."""
    return bool(SUMMARY_FAILURE.search(plain) or failing_test_lines(plain))


def task_output(output):
    """A task's own output, without terminal colours or a runner's per-line labels."""
    return TASK_LABEL.sub("", strip_ansi(output))


# Pick an excerpt, not a verdict. Prefer a concrete diagnostic to a test count or a wrapper's final status.
DIAGNOSTIC = re.compile(r"error:|\berror [A-Z]+\d+|\bnot found\b|no such file|failed to spawn", re.IGNORECASE)
FAILURE = re.compile(r"\b(?:error|fail(?:ed|ure)?|deselected)\b", re.IGNORECASE)


def failure_line(plain):
    """One output line for a person to judge, even when the runner has no recognizable summary."""
    lines = [line.strip() for line in plain.splitlines() if line.strip()]
    for pattern in (DIAGNOSTIC, NO_TESTS_RAN_OUTPUT, NO_TESTS_EXIT_ZERO, FAILURE):
        for line in lines:
            if pattern.search(line):
                return line
    return lines[-1] if lines else "no output"


def cannot_start_line(code, output):
    """The first output line that shows the tool could not start, or None. A passing run, a run whose runner summary
    reports failures and a run with failing-test lines never read as one: a test's own output may quote the text."""
    plain = strip_ansi(output)
    if code == 0 or reports_test_failure(plain):
        return None

    for line in plain.splitlines():
        stripped = line.strip()
        if is_runner_cannot_start_line(stripped) or SHELL_OR_SHIM_CANNOT_START.search(stripped):
            return stripped

    return None


def environment_gap_line(code, output):
    """The first output line that shows an unset environment variable or a refused connection, for a failed run whose
    output holds no runner summary, else None. A run with a runner summary ran tests: its failure is the code's."""
    if code == 0:
        return None

    plain = strip_ansi(output)
    if runner_summaries(plain, limit=1):
        return None

    for line in plain.splitlines():
        stripped = line.strip()
        # Anchored to the line start, so a code frame that quotes the phrase (`4 |  raise X("A is not set")`) misses.
        if ENVIRONMENT_GAP_LINE.match(stripped):
            return stripped

    return None


def is_runner_cannot_start_line(stripped):
    """True when a stripped output line is a runner's cannot-start line. The runner text must open the line, after the
    tool's own `error: ` prefix, so a traceback line such as `AssertionError: Command not found: uv` does not read as
    one."""
    runner_text = re.sub(r"^error: ", "", stripped, flags=re.IGNORECASE)
    return bool(RUNNER_CANNOT_START.match(runner_text))


def missing_tool(code, output):
    """The name of the program a shell, dash, zsh or pyenv `not found` line says is missing, when the run exited 127
    (the shell could not find the program), or None for any other exit or when the output names no such program."""
    if code != script_utils.COMMAND_NOT_FOUND_EXIT_CODE:
        return None

    for line in strip_ansi(output).splitlines():
        found = NOT_FOUND_LINE.match(line.strip())
        if not found:
            continue
        names = [name for name in found.groupdict().values() if name]
        if names:
            return names[0]
    return None


def tool_not_found_text(tool):
    """`<tool> not found on PATH`."""
    return f"{tool} not found on PATH"


def check_verdict(command, code, output):
    """The one pass judgement on a finished check command: PASSED, FAILED (non-zero exit), FAILED_EXIT_ZERO (exit 0
    while a runner summary reports failures, whatever the command: a wrapper swallowed the runner's exit code, or the
    command printed a log), NO_TESTS_RAN (exit 0 from a test command whose output says no test ran: a filter that
    matched nothing, judged only for a command with a step that can print its own summary
    (`prints_own_runner_summary`), `Ran 0 tests`, or jest finding none; unreadable command text counts as a test
    command here) or NOT_RUN (`code` None: the command timed out). It judges the exit code and the output only;
    whether a failure is a setup-fault or a defect is for the caller."""
    if code is None:
        return NOT_RUN
    if code != 0:
        return FAILED

    plain = strip_ansi(output)
    summaries = runner_summaries(plain, limit=None)
    if SUMMARY_FAILURE.search("\n".join(summaries)):
        return FAILED_EXIT_ZERO
    if prints_own_runner_summary(command) and matches_no_test(command, code, plain):
        return NO_TESTS_RAN
    may_run_tests = runs_tests(command) or not is_readable(command)
    if may_run_tests and (NO_TESTS_RAN_OUTPUT.search(plain) or NO_TESTS_EXIT_ZERO.search(plain)):
        return NO_TESTS_RAN
    return PASSED
