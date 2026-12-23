"""How to read a test runner's output: the runner's summary lines, the passed-test count, and whether a filtered run
reported any passed test. Whether a command runs tests is check_scope's."""

import pathlib
import re

import bash_ast
from ansi_text import strip_ansi
from check_runners import names_test_runner
from check_scope import names_test_filter, runs_tests

# `N passed` (pytest, vitest, jest, playwright, cargo), `N passing` (mocha), `N pass` (bun).
PASSED_TESTS = re.compile(r"([1-9]\d*) pass(?:ed|ing)?\b")
GO_PACKAGE_OK = re.compile(r"^ok[ \t]+\S+\t(?:[\d.]+s|\(cached\)).*$", re.MULTILINE)
VITEST_TESTS_LINE = re.compile(
    r"^(?P<indent>[ \t]*)Tests(?P<gap>[ \t]+)(?P<rest>(?P<states>\S[^\n]*?)(?: \(\d+\))?)[ \t]*$", re.MULTILINE
)
# The states of a `Tests` line that are read as counts; a state of more than one word is not.
VITEST_COUNT_STATES = re.compile(r"no tests|\d+ \w+(?: \| \d+ \w+)*")
VITEST_FILES_LINE = re.compile(r"^ *Test Files  +(\S.*?)\s*$", re.MULTILINE)
# `<states> (<total>)`.
VITEST_TOTALLED_STATES = re.compile(r"(.+) \((\d+)\)")
JEST_TESTS_LINE = re.compile(r"^Tests: +(\S.*?)\s*$", re.MULTILINE)
MAX_RUNNER_SUMMARIES = 5
# The mark node --test's spec reporter prints in front of a summary line.
INFO_MARK = "\N{INFORMATION SOURCE}"
OTHER_PASSED_TESTS = re.compile(rf"[1-9]\d* (?:tests? passed|flaky)\b|^(?:#|{INFO_MARK}) pass [1-9]", re.MULTILINE)
# Pytest's summary line with the `=` bars, then without them: no line matches both.
PYTEST_SUMMARY_LINES = (
    re.compile(r"^=+ .*\b\d+ (?:passed|failed|errors?)\b.* in [\d.:]+s.*=+$", re.MULTILINE),
    re.compile(r"^(?:\d+ \w+, )*\d+ (?:passed|failed|errors?)\b.* in [\d.:]+s\b.*$", re.MULTILINE),
)
PYTEST_BROKEN_COUNT = re.compile(r"(\d+) (?:failed|errors?)\b")
# The one-line summaries: pytest (with or without the `=` bars), vitest, jest, mocha, cargo, bun, playwright,
# node --test and the dotfiles suite runner.
SUMMARY_LINES = (
    *PYTEST_SUMMARY_LINES,
    re.compile(r"^Tests:\s.*\btotal\b.*$", re.MULTILINE),
    re.compile(r"^[ \t]*[1-9]\d* passing\b.*$", re.MULTILINE),
    re.compile(r"^test result: (?:FAILED\. |\w+\. (?=[1-9]))\d+ passed.*$", re.MULTILINE),
    re.compile(r"^[ \t]*[1-9]\d* pass$", re.MULTILINE),
    re.compile(r"^[ \t]*[1-9]\d* (?:passed|failed)\b.*\([\d.]+m?s\)$", re.MULTILINE),
    re.compile(rf"^(?:#|{INFO_MARK}) pass [1-9]\d*$", re.MULTILINE),
    # The dotfiles suite runner's total: `N tests in M files, wall-clock ..., K failed`.
    re.compile(r"^[1-9]\d* tests in \d+ files, .*\b\d+ failed$", re.MULTILINE),
    # The failure counts, kept only above zero: mocha, bun, node --test, playwright and go.
    re.compile(r"^[ \t]*[1-9]\d* failing\b.*$", re.MULTILINE),
    re.compile(r"^[ \t]*[1-9]\d* fail$", re.MULTILINE),
    re.compile(rf"^(?:#|{INFO_MARK}) fail [1-9]\d*$", re.MULTILINE),
    re.compile(r"^[ \t]*[1-9]\d* failed$", re.MULTILINE),
    re.compile(r"^FAIL\t\S+.*$", re.MULTILINE),
)
# unittest and Django: `Ran N tests in Xs`, then `OK` or `FAILED (...)` on a later line.
UNITTEST_TEST_LINE = re.compile(r"^(?P<name>test\w*) \((?P<owner>[\w.]+)\)", re.MULTILINE)
UNITTEST_SUMMARY = re.compile(r"^(Ran ([1-9]\d*) tests? in [\d.]+s)\s*\n+\s*(OK\b[^\n]*|FAILED\b[^\n]*)", re.MULTILINE)
# A command substitution `$(...)` or backticks: its runner's output goes into the outer command, not into its report.
SUBSTITUTION = re.compile(r"\$\([^)]*\)|`[^`]*`")
GO_NO_TESTS = "[no tests to run]"
UNITTEST_SKIPPED = re.compile(r"^(?:OK|FAILED) \(.*\bskipped=(\d+)", re.MULTILINE)
# Python's FileNotFoundError and ModuleNotFoundError, and Node's ENOENT and module lookup.
MISSING_NAME = re.compile(
    r"(?:no such file or directory(?:: |, \w+ )(?:PosixPath\()?|No module named |Cannot find module )"
    r"['\"]([^'\"\n]+)['\"]",
    re.IGNORECASE,
)


def vitest_test_counts(output):
    """The last Vitest Tests summary, without the total, or empty if none was printed."""
    summaries = list(vitest_summaries(strip_ansi(output)))
    return summaries[-1]["states"] if summaries else ""


def vitest_summaries(plain):
    for line in VITEST_TESTS_LINE.finditer(plain):
        if VITEST_COUNT_STATES.fullmatch(line["states"]):
            yield line


def pytest_broken_count(plain):
    """The failed plus error count of pytest's summary line in colour-free output, None unless there is exactly one
    summary line."""
    summaries = []
    for pattern in PYTEST_SUMMARY_LINES:
        summaries += pattern.findall(plain)
    if len(summaries) != 1:
        return None
    counts = PYTEST_BROKEN_COUNT.findall(summaries[0])
    return sum(int(count) for count in counts)


def failed_count(runner, output):
    """The failed plus error count of the runner's own summary line, None when it cannot be read."""
    plain = strip_ansi(output)
    if runner == "pytest":
        return pytest_broken_count(plain)

    states = _summary_states(runner, plain)
    if states is None:
        return None
    failed = re.search(r"(\d+) failed", states)
    return int(failed[1]) if failed else 0


def unittest_skipped_count(output):
    """How many tests a unittest or Django run says it skipped."""
    return sum(int(count) for count in UNITTEST_SKIPPED.findall(strip_ansi(output)))


def missing_names(output):
    """The last part of each file or module name the output reports as missing, which two checkouts share."""
    return {pathlib.PurePosixPath(found).name for found in MISSING_NAME.findall(strip_ansi(output))}


def vitest_ran_every_test(plain):
    """Whether the states on the `Test Files` and `Tests` lines each add up to their total: a run that bailed leaves
    tests out, and the tests of a file that never started are missing from the `Tests` total."""
    file_lines = VITEST_FILES_LINE.findall(plain)
    files = file_lines[-1] if file_lines else None
    tests = _summary_states("vitest", plain)
    return _states_add_up(files) and _states_add_up(tests)


def _summary_states(runner, plain):
    """The text of the last `Tests` summary line of vitest or jest, None when there is none."""
    if runner == "jest":
        found = JEST_TESTS_LINE.findall(plain)
    else:
        # A failure is compared only over the line as vitest lays it out: spaces, at least two after `Tests`.
        found = [
            line["rest"]
            for line in VITEST_TESTS_LINE.finditer(plain)
            if "\t" not in line["indent"] + line["gap"] and len(line["gap"]) >= 2
        ]
    return found[-1] if found else None


def _states_add_up(states):
    totalled = VITEST_TOTALLED_STATES.fullmatch(states or "")
    if not totalled:
        return False
    counted = sum(int(count) for count in re.findall(r"\d+", totalled[1]))
    return counted == int(totalled[2])


def unittest_test_id(name, owner):
    """The dotted id of the test `name (owner)`; Python before 3.11 leaves the method out of the owner."""
    return owner if owner.endswith(f".{name}") else f"{owner}.{name}"


def ran_test_ids(output):
    """The ids of the tests a unittest or Django run at verbosity 2 names. A test with a docstring prints its result
    on the next line, so only the name line is read."""
    plain = strip_ansi(output)
    return {unittest_test_id(found["name"], found["owner"]) for found in UNITTEST_TEST_LINE.finditer(plain)}


def shows_passed_test(output):
    """Whether the output reports a passed test, ava's `N tests passed`, node's `pass N` and Playwright's `N flaky`
    (passed on a retry) included, which `passed_test_count` does not count. A skipped unittest test did not pass."""
    if passed_test_count(output) > unittest_skipped_count(output):
        return True
    return OTHER_PASSED_TESTS.search(strip_ansi(output)) is not None


def passed_test_count(output):
    """How many tests the runner output says passed: the sum of every PASSED_TESTS count, plus each go package
    line that ran tests, plus the N of each unittest `Ran N tests` that ends in OK (a skipped test counts as ran).
    Colour escapes are ignored. 0 when the output reports none."""
    plain = strip_ansi(output)
    total = sum(int(number) for number in PASSED_TESTS.findall(plain))
    total += sum(1 for line in GO_PACKAGE_OK.findall(plain) if GO_NO_TESTS not in line)
    for match in UNITTEST_SUMMARY.finditer(plain):
        if match.group(3).startswith("OK"):
            total += int(match.group(2))
    return total


def runner_summaries(output, limit=MAX_RUNNER_SUMMARIES):
    """The runner's own summary lines in the output, in the order printed, without repeats, at most
    `limit` (None for all): pytest, unittest and Django, vitest, jest, mocha, cargo, bun, playwright, node --test,
    go and the dotfiles suite runner. A chained command prints one per runner. Go's package lines count as one
    summary. Empty when the output holds none."""
    plain = strip_ansi(output)
    found = []
    for pattern in SUMMARY_LINES:
        found += [(match.start(), match.group(0).strip(" =\t")) for match in pattern.finditer(plain)]

    for match in vitest_summaries(plain):
        if re.search(r"\b[1-9]\d* (?:passed|failed)\b", match["states"]):
            found.append((match.start(), match.group(0).strip()))
    for match in UNITTEST_SUMMARY.finditer(plain):
        found.append((match.start(), f"{match.group(1)}: {match.group(3)}"))

    go_packages = [match for match in GO_PACKAGE_OK.finditer(plain) if GO_NO_TESTS not in match.group(0)]
    if go_packages:
        found.append((go_packages[0].start(), f"go: {len(go_packages)} packages ok"))

    ordered = [text for _position, text in sorted(found)]
    return list(dict.fromkeys(ordered))[:limit]


def command_without_piped_stages(command):
    """The command text with each pipeline stage that feeds a later stage left out: the last stage owns the output
    and the exit code, so an earlier stage's report never reaches them. A command that cannot be read as shell
    comes back whole."""
    parsed = bash_ast.read_command(command)
    if not parsed.readable:
        return command

    owners = []
    for statement in parsed.statements:
        feeds_pipe = bash_ast.next_in_pipeline(parsed, statement.index) is not None
        if not feeds_pipe:
            owners.append(" ".join(statement.all_words))
    return "\n".join(owners)


def matches_no_test(command, code, output):
    """True for a filtered test run that exits 0 and reports no passed test. A filter that matches nothing exits 0
    in vitest, jest and cargo, so the exit code alone reads it as passing. A runner inside a command substitution
    or piped into another command is not judged: the output does not carry its report."""
    judged = command_without_piped_stages(SUBSTITUTION.sub("", command))
    names_runner = names_test_runner(judged) or runs_tests(judged)
    if code != 0 or not names_runner:
        return False

    if not names_test_filter(judged):
        return False
    return passed_test_count(output) == 0
