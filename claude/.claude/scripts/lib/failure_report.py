"""The failed tests of one test run, each with a hash that stays the same when two checkouts fail the same way: from
unittest and Django's text report, or from the report file another runner writes."""

import hashlib
import pathlib
import re
import sys
from typing import NamedTuple
from xml.etree import ElementTree

from ansi_text import strip_ansi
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
TEXT_REFUSALS = (
    (re.compile(r"^!{5,}", re.MULTILINE), "pytest stopped before running every test"),
    (
        re.compile(
            r"Required test coverage of .* not reached|Coverage failure:"
            r"|Coverage for .* does not meet .* threshold|Coverage data for .* was not found"
        ),
        "a coverage threshold failed",
    ),
)
JUNIT_KEY_SUFFIXES = {"failure": "", "error": " (error)"}
PACKAGE_FOLDERS = frozenset({"node_modules", ".venv", "venv", "site-packages"})
# `path:line: in function`, or `path:line` alone. A line that starts with `E` or `>` quotes the failure.
PYTEST_FRAME = re.compile(r"(?!E\s|>)(?P<path>\S[^:]*):(?P<line>\d+)(?:: in (?P<function>.+))?")
SOURCE_INDENT = "    "
CARET_LINE = re.compile(r"[\s~]*\^[\s^~]*")


class FailureReport(NamedTuple):
    """`blocks` is {test: sha256}, None when the run cannot be compared; `problem` then says why."""

    blocks: dict | None
    problem: str


class Frame(NamedTuple):
    file: pathlib.Path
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
    """The report of a run that wrote `report_file`, keyed `<classname>::<name>`. `folder` is where the runner started,
    relative to `root`."""
    plain = strip_ansi(output)
    for pattern, reason in TEXT_REFUSALS:
        if pattern.search(plain):
            return FailureReport(None, reason)

    try:
        failures = _junit_failures(report_file)
    except (OSError, ElementTree.ParseError) as error:
        print(f"failure report: cannot read {report_file}: {error}", file=sys.stderr)
        return FailureReport(None, NO_REPORT)
    if not failures:
        return FailureReport(None, NO_NAMED_FAILURE)

    resolved_root = pathlib.Path(root).resolve()
    start = resolved_root / folder
    # Longest first, so one spelling of the root is not replaced inside the other.
    root_texts = sorted({str(root), str(resolved_root)}, key=len, reverse=True)
    blocks = {}
    for test, texts in failures.items():
        compared = []
        for text in texts:
            try:
                comparable = _comparable_text(text, resolved_root, start)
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


def failed_count(runner, output):
    """The failed plus error count of the runner's own summary line, None when it cannot be read."""
    if runner != "pytest":
        return None
    plain = strip_ansi(output)
    return pytest_broken_count(plain)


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


def _comparable_text(text, root, start):
    """`text` with each frame of a repo file as path, function and source line, and every other frame dropped. None when
    no frame is in the repo."""
    kept = []
    names_repo_line = False
    in_frame = False
    for line in text.splitlines():
        frame = _read_frame(line, start)
        if frame:
            in_frame = True
            frame_text = _repo_frame_text(frame, root)
            if frame_text is not None:
                kept.append(frame_text)
                names_repo_line = True
            continue

        # The source a frame prints; the source line is read from the file instead.
        if in_frame and line.startswith(SOURCE_INDENT):
            continue
        in_frame = False
        if not CARET_LINE.fullmatch(line):
            kept.append(line)

    if not names_repo_line:
        return None
    return "\n".join(kept)


def _read_frame(line, start):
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
    if not frame.file.is_relative_to(root):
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
