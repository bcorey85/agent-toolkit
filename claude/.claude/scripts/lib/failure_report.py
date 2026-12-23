"""The failed tests of one test run, each with a hash that stays the same when two checkouts fail the same way: from
unittest and Django's text report, or from the report file another runner writes."""

import hashlib
import json
import pathlib
import re
import sys
from typing import NamedTuple
from xml.etree import ElementTree

from ansi_text import strip_ansi
from source_paths import ENVIRONMENT_FOLDERS
from test_run_output import UNITTEST_SUMMARY, pytest_broken_count

# A stored result of another version is never compared.
READER_VERSION = 2

TRACEBACK_START = "Traceback (most recent call last):"
TRACEBACK_FRAME = re.compile(r'  File "([^"]+)", line \d+, in (.*)')
# Values that differ on every run of the same failure.
RANDOM_VALUE = re.compile(
    r"(?<![0-9a-fA-F])[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}(?![0-9a-fA-F])"
    r"|\bat 0x[0-9a-fA-F]+"
)

UNITTEST_RULE = "=" * 70
UNITTEST_DASH_RULE = "-" * 70
UNITTEST_BLOCK_TITLE = re.compile(r"(FAIL|ERROR): (.+)")
UNITTEST_FAILURE_COUNT = re.compile(r"(?:\(|, )failures=(\d+)")
UNITTEST_ERROR_COUNT = re.compile(r"(?:\(|, )errors=(\d+)")
CARET_CHARACTERS = set("^~ ")

UNREADABLE_UNITTEST = "the output does not name each failed test with its traceback"
NO_REPORT = "the runner wrote no report, so its failures cannot be compared"
NO_NAMED_FAILURE = "the report names no failed test"
# What the output says when a run failed for something its report does not name.
COVERAGE_REFUSAL = (
    re.compile(
        r"Required test coverage of .* not reached|Coverage failure:"
        r"|Coverage for .* does not meet .* threshold|Coverage data for .* was not found"
    ),
    "a coverage threshold failed",
)
TEXT_REFUSALS = {
    "pytest": (
        (re.compile(r"^!{5,}", re.MULTILINE), "pytest stopped before running every test"),
        COVERAGE_REFUSAL,
    ),
    "vitest": (
        COVERAGE_REFUSAL,
        (
            re.compile(r"^\s*⎯+ +(?:Unhandled Errors|Async Leaks)\b|^ +Errors +\d+ errors?\b", re.MULTILINE),
            "vitest reported an error outside its tests",
        ),
    ),
    "jest": (
        COVERAGE_REFUSAL,
        (re.compile(r"^\s*Cause:\s*$", re.MULTILINE), "an error has a cause that jest's report leaves out"),
    ),
}
SUMMARY_LINES = {
    "vitest": re.compile(r"^ *Tests  +(\S.*?)\s*$", re.MULTILINE),
    "jest": re.compile(r"^Tests: +(\S.*?)\s*$", re.MULTILINE),
}
VITEST_FILES_LINE = re.compile(r"^ *Test Files  +(\S.*?)\s*$", re.MULTILINE)
# `<states> (<total>)`.
VITEST_TOTALLED_STATES = re.compile(r"(.+) \((\d+)\)")
STOPPED_VITEST = "vitest stopped before running every test"
JUNIT_KEY_SUFFIXES = {"failure": "", "error": " (error)"}
PACKAGE_FOLDERS = ENVIRONMENT_FOLDERS | {"site-packages"}
# `path:line: in function`, or `path:line` alone. A line that starts with `E` or `>` quotes the failure.
PYTEST_FRAME = re.compile(r"(?!E\s|>)(?P<path>\S[^:]*):(?P<line>\d+)(?:: in (?P<function>.+))?")
SOURCE_INDENT = "    "
CARET_LINE = re.compile(r"[\s~]*\^[\s^~]*")
# An arrow (U+276F), then `<function> <path>:<line>:<column>`, or without the function.
VITEST_FRAME = re.compile(r" \u276f (?:(?P<function>.+?) )?(?P<path>\S+):(?P<line>\d+):\d+")
# `at <function> (<path>:<line>:<column>)`, `at <path>:<line>:<column>`, or a frame with no file.
JEST_FRAME = re.compile(
    r"\s+at (?:(?:(?P<function>.+?) \()?(?P<path>.+?):(?P<line>\d+):\d+\)?|.*\((?:<anonymous>|native)\))"
)
JS_FRAMES = {"vitest": VITEST_FRAME, "jest": JEST_FRAME}


class FailureReport(NamedTuple):
    """`blocks` is {test: sha256}, None when the run cannot be compared; `problem` then says why."""

    blocks: dict | None
    problem: str


class ReportedFailures(NamedTuple):
    """`texts` is {test: the texts of its failures}; `problem` says why the report cannot be compared, else it is
    empty."""

    texts: dict
    problem: str


class Frame(NamedTuple):
    """`file` is None for a JavaScript frame that names no existing file."""

    file: pathlib.Path | None
    line: int
    function: str


def root_prefix(path):
    return str(pathlib.Path(path).resolve()) + "/"


def mask_random_values(text):
    return RANDOM_VALUE.sub("<random>", text)


def read_unittest(root, output, left_out_dirs=()):
    """The report of a unittest-format run (`-m unittest` or `manage.py test`), keyed `<KIND>: <header>`."""
    blocks = _unittest_blocks(root, output, left_out_dirs)
    if blocks is None:
        return FailureReport(None, UNREADABLE_UNITTEST)
    return FailureReport(blocks, "")


def read_report(root, folder, runner, report_file, output):
    """The report of a pytest, vitest or jest run that wrote `report_file`, keyed `<classname>::<name>`, for jest
    `<file>::<describe titles>::<title>`. `folder` is where the runner started, relative to `root`."""
    plain = strip_ansi(output)
    refusal = _output_refusal(runner, plain)
    if refusal:
        return FailureReport(None, refusal)

    resolved_root = pathlib.Path(root).resolve()
    try:
        found = _reported_failures(runner, report_file, resolved_root)
    # A KeyError, TypeError or AttributeError is a jest report of another shape.
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ElementTree.ParseError) as error:
        print(f"failure report: cannot read {report_file}: {error!r}", file=sys.stderr)
        return FailureReport(None, NO_REPORT)
    if found.problem:
        return FailureReport(None, found.problem)
    failures = found.texts

    start = resolved_root / folder
    # Longest first, so one spelling of the root is not replaced inside the other.
    root_texts = sorted({str(root), str(resolved_root)}, key=len, reverse=True)
    blocks = {}
    for test, texts in failures.items():
        compared = []
        for text in texts:
            try:
                comparable = _comparable_text(text, resolved_root, start, runner)
            except OSError as error:
                return FailureReport(None, f"{test}: a source file it names cannot be read: {error}")
            if comparable is None:
                return FailureReport(None, f"{test}: the report names no line in this repo")
            compared.append(comparable)

        block_text = "\0\0\0".join(compared)
        for root_text in root_texts:
            block_text = block_text.replace(root_text, "<root>")
        block_text = mask_random_values(block_text)
        blocks[test] = hashlib.sha256(block_text.encode()).hexdigest()
    return FailureReport(blocks, "")


def _output_refusal(runner, plain):
    """Why the output shows that the report does not hold every failure of the run, or ""."""
    for pattern, reason in TEXT_REFUSALS[runner]:
        if pattern.search(plain):
            return reason
    if runner == "vitest" and not _vitest_ran_every_test(plain):
        return STOPPED_VITEST
    return ""


def _reported_failures(runner, report_file, root):
    """The ReportedFailures of the file the runner wrote. An unreadable file raises."""
    if runner == "jest":
        report = json.loads(pathlib.Path(report_file).read_text(encoding="utf-8"))
        outside = _jest_outside_tests(report, root)
        if outside:
            return ReportedFailures({}, outside)
        texts = _jest_failures(report, root)
    else:
        texts = _junit_failures(report_file)
    if not texts:
        return ReportedFailures({}, NO_NAMED_FAILURE)
    return ReportedFailures(texts, "")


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


def _summary_states(runner, plain):
    """The text of the last `Tests` summary line of vitest or jest, None when there is none."""
    found = SUMMARY_LINES[runner].findall(plain)
    return found[-1] if found else None


def _vitest_ran_every_test(plain):
    """Whether the states on the `Test Files` and `Tests` lines each add up to their total: a run that bailed leaves
    tests out, and the tests of a file that never started are missing from the `Tests` total."""
    file_lines = VITEST_FILES_LINE.findall(plain)
    files = file_lines[-1] if file_lines else None
    tests = _summary_states("vitest", plain)
    return _states_add_up(files) and _states_add_up(tests)


def _states_add_up(states):
    totalled = VITEST_TOTALLED_STATES.fullmatch(states or "")
    if not totalled:
        return False
    counted = sum(int(count) for count in re.findall(r"\d+", totalled[1]))
    return counted == int(totalled[2])


def _jest_outside_tests(report, root):
    """Why a jest report holds a failure that none of its tests names, or ""."""
    for suite in report["testResults"]:
        failed_tests = [test for test in suite["assertionResults"] if test["status"] == "failed"]
        if suite["status"] == "failed" and not failed_tests:
            return f"{_jest_file(suite, root)} failed outside its tests"
    if report["numRuntimeErrorTestSuites"] > 0:
        return "a jest test file failed outside its tests"
    return ""


def _jest_failures(report, root):
    """{test: the texts of its failures, in report order}."""
    failures = {}
    for suite in report["testResults"]:
        relative = _jest_file(suite, root)
        for test in suite["assertionResults"]:
            if test["status"] != "failed":
                continue
            key = "::".join([relative, *test["ancestorTitles"], test["title"]])
            texts = [strip_ansi(message) for message in test["failureMessages"]]
            failures.setdefault(key, []).extend(texts)
    return failures


def _jest_file(suite, root):
    file = pathlib.Path(suite["name"]).resolve()
    return file.relative_to(root).as_posix()


def _junit_failures(report_file):
    """{test: the texts of its failures, in report order}."""
    tree = ElementTree.parse(report_file)
    failures = {}
    for case in tree.getroot().iter("testcase"):
        for element in case:
            suffix = JUNIT_KEY_SUFFIXES.get(element.tag)
            if suffix is None:
                continue
            key = f"{case.get('classname', '')}::{case.get('name', '')}{suffix}"
            failures.setdefault(key, []).append(element.text or "")
    return failures


def _comparable_text(text, root, start, runner):
    """`text` with each frame of a repo file as path, function and source line, and every other frame dropped. None when
    no frame is in the repo."""
    prints_source = runner == "pytest"
    kept = []
    names_repo_line = False
    in_frame = False
    for line in text.splitlines():
        frame = _read_pytest_frame(line, start) if prints_source else _read_js_frame(JS_FRAMES[runner], line, start)
        if frame:
            in_frame = True
            frame_text = _repo_frame_text(frame, root)
            if frame_text is not None:
                kept.append(frame_text)
                names_repo_line = True
            continue

        if prints_source:
            # The source a frame prints; the source line is read from the file instead.
            if in_frame and line.startswith(SOURCE_INDENT):
                continue
            in_frame = False
            if CARET_LINE.fullmatch(line):
                continue
        kept.append(line)

    if not names_repo_line:
        return None
    return "\n".join(kept)


def _read_js_frame(pattern, line, start):
    match = pattern.fullmatch(line)
    if not match:
        return None
    if match["path"] is None:
        return Frame(None, 0, "")
    file = (start / match["path"]).resolve()
    if not file.is_file():
        return Frame(None, 0, "")
    return Frame(file, int(match["line"]), match["function"] or "")


def _read_pytest_frame(line, start):
    match = PYTEST_FRAME.fullmatch(line)
    if not match:
        return None
    file = (start / match["path"]).resolve()
    # With no function, only an existing file tells a frame from text that ends in `:<number>`.
    if match["function"] is None and not file.is_file():
        return None
    return Frame(file, int(match["line"]), match["function"] or "")


def _repo_frame_text(frame, root):
    """None for a frame outside the repo's own files."""
    if frame.file is None or not frame.file.is_relative_to(root):
        return None
    relative = frame.file.relative_to(root)
    if not PACKAGE_FOLDERS.isdisjoint(relative.parts):
        return None

    source_lines = frame.file.read_text(errors="replace").splitlines()
    source = ""
    if 0 < frame.line <= len(source_lines):
        source = source_lines[frame.line - 1].strip()
    return "\0".join([relative.as_posix(), frame.function, source])


def _unittest_blocks(root, output, left_out_dirs):
    """{"<KIND>: <header>": hash of the block's tracebacks} for each `FAIL:` or `ERROR:` block, or None when the report
    cannot be compared block by block: it holds U+FFFD, has not exactly one summary, the summary is `OK`, the summary
    reports `unexpected successes=`, its counts differ from the block counts, a header repeats or a block has no
    traceback. The summary may be followed by more lines. Only frames inside `root` count, as a path relative to it with
    the function and source text and no line number; frames whose first folder is in `left_out_dirs` are dropped too.
    The values `mask_random_values` masks do not count."""
    plain = strip_ansi(output)
    if "\ufffd" in plain:
        return None

    summaries = list(UNITTEST_SUMMARY.finditer(plain))
    if len(summaries) != 1:
        return None

    summary = summaries[0]
    summary_line = summary[3]
    if not summary_line.startswith("FAILED") or "unexpected successes=" in summary_line:
        return None

    blocks = split_failure_blocks(plain[: summary.start()])
    failures = [block for block in blocks if block[0] == "FAIL"]
    errors = [block for block in blocks if block[0] == "ERROR"]
    counts_match = len(failures) == _summary_count(UNITTEST_FAILURE_COUNT, summary_line) and len(errors) == (
        _summary_count(UNITTEST_ERROR_COUNT, summary_line)
    )
    if not blocks or not counts_match:
        return None

    prefix = root_prefix(root)
    hashes = {}
    for kind, header, block_lines in blocks:
        key = f"{kind}: {header}"
        segments = _traceback_segments(block_lines)
        if key in hashes or not segments:
            return None
        texts = [_segment_text(segment, prefix, left_out_dirs) for segment in segments]
        block_text = mask_random_values("\0\0\0".join(texts))
        hashes[key] = hashlib.sha256(block_text.encode()).hexdigest()
    return hashes


def _summary_count(pattern, summary_line):
    found = pattern.search(summary_line)
    return int(found[1]) if found else 0


def split_failure_blocks(body):
    """[(KIND, header text, block lines)] of the unittest report text before its summary."""
    lines = body.splitlines()
    while lines and not lines[-1].strip():
        lines.pop()
    if lines and lines[-1] == UNITTEST_DASH_RULE:
        lines.pop()

    blocks = []
    current = None
    for index, line in enumerate(lines):
        if line == UNITTEST_RULE:
            current = None
            title = UNITTEST_BLOCK_TITLE.fullmatch(lines[index + 1]) if index + 1 < len(lines) else None
            if title:
                current = (title[1], title[2], [])
                blocks.append(current)
            continue
        if current is not None and not (index > 0 and lines[index - 1] == UNITTEST_RULE):
            current[2].append(line)
    return blocks


def _traceback_segments(block_lines):
    """The lines of each traceback of one block, split at each `Traceback (most recent call last):` line."""
    segments = []
    for line in block_lines:
        if line == TRACEBACK_START:
            segments.append([])
        elif segments:
            segments[-1].append(line)
    return segments


def _segment_text(segment_lines, root_prefix, left_out_dirs):
    """The comparable text of one traceback: each frame inside the root as relative path, function and source text
    (no line number, no caret lines), then the exception lines after the last frame."""
    parts = []
    index = 0
    while index < len(segment_lines):
        frame = TRACEBACK_FRAME.fullmatch(segment_lines[index])
        if not frame:
            break
        index += 1
        source_lines = []
        while index < len(segment_lines) and segment_lines[index].startswith(SOURCE_INDENT):
            source = segment_lines[index]
            if not set(source) <= CARET_CHARACTERS:
                source_lines.append(source.strip())
            index += 1
        if not frame[1].startswith(root_prefix):
            continue
        relative = frame[1][len(root_prefix) :]
        if relative.split("/", 1)[0] in left_out_dirs:
            continue
        parts.append("\0".join([relative, frame[2], "\n".join(source_lines)]))

    exception_lines = segment_lines[index:]
    while exception_lines and not exception_lines[-1].strip():
        exception_lines.pop()
    parts.append("\n".join(exception_lines))
    return "\0\0".join(parts)
