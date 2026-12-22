"""The failed tests of a finished test command, as the selectors that run only them again: Django, `-m unittest` with
labels, and pytest."""

import re

import check_output
import check_scope
import command_words
from ansi_text import strip_ansi

# `test_x (mod.Class.test_x)`, the older `test_x (mod.Class)`, and either with a subtest suffix.
UNITTEST_HEADER = re.compile(r"(?:FAIL|ERROR): (?P<name>\w+) \((?P<owner>[\w.]+)\)(?: .*)?")
# A fixture's header names no test: its owner, the class or the module, is what runs it again.
FIXTURE_NAMES = frozenset({"setUpClass", "tearDownClass", "setUpModule", "tearDownModule"})
PYTEST_SUMMARY = re.compile(r"^(?:=+ )?(?P<counts>\d+ \w+(?:, \d+ \w+)*) in [\d.]+s\b", re.MULTILINE)
PYTEST_BROKEN_COUNT = re.compile(r"(\d+) (?:failed|errors?)\b")
PYTEST_NODE_LINE = re.compile(r"^(?:FAILED|ERROR) (?P<node>[^\s\[]+::[^\s\[]+)(?=\[| - |$)", re.MULTILINE)


def failed_tests(command, output, repo_root):
    """The selectors of every failed test in the command's output, empty when they cannot all be named."""
    steps = check_scope.test_steps(command)
    if len(steps) != 1:
        return []
    if check_scope.runs_only_unittest_format_step(command):
        if _runs_unittest_without_labels(steps[0]):
            return []
        return _unittest_selectors(output, repo_root)
    if check_scope.listed_pytest([command])[0]:
        return _pytest_selectors(output)
    return []


def _runs_unittest_without_labels(words):
    """Whether the step is `-m unittest` that finds its own tests: `discover`, or no label."""
    if "unittest" not in words:
        return False
    arguments = words[words.index("unittest") + 1 :]
    operands = command_words.operand_positions(arguments, lambda word: word == "-k")
    return not operands or "discover" in arguments


def _unittest_selectors(output, repo_root):
    blocks = check_output.failure_blocks(repo_root, output, ())
    if not blocks:
        return []

    selectors = []
    for title in blocks:
        header = UNITTEST_HEADER.fullmatch(title)
        if not header or "_FailedTest" in header["owner"]:
            return []
        name, owner = header["name"], header["owner"]
        if name not in FIXTURE_NAMES and not owner.endswith(f".{name}"):
            owner = f"{owner}.{name}"
        selectors.append(owner)
    return list(dict.fromkeys(selectors))


def _pytest_selectors(output):
    plain = strip_ansi(output)
    summaries = list(PYTEST_SUMMARY.finditer(plain))
    if len(summaries) != 1:
        return []

    broken = sum(int(count) for count in PYTEST_BROKEN_COUNT.findall(summaries[0]["counts"]))
    nodes = PYTEST_NODE_LINE.findall(plain)
    if len(nodes) != broken:
        return []
    return list(dict.fromkeys(nodes))
