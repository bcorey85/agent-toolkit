"""Reading a coder hand-back report: whether it holds a plan-impact record, the open questions, the eng-spec marker,
the why and behavior notes, and the findings reported as already applied."""

import pathlib
import re
import sys

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent.parent / "lib")]
import plan_impact
import script_utils

OPEN_QUESTIONS_LINE = re.compile(r"^[ \t>*`_-]*OPEN QUESTIONS[*`_]*:[*`_]*[ \t]*(.*)$", re.M)
ALREADY_APPLIED_MARKER = "ALREADY APPLIED"
UNREADABLE_QUOTE_LIMIT = 120


def open_questions(report):
    # The strings of the report's `OPEN QUESTIONS: <JSON list of strings>` line. `none` or no such line means none. Any
    # other value that is not a JSON list of strings comes back as one flagged item. Only the first such line is read.
    found = OPEN_QUESTIONS_LINE.search(report)
    if not found:
        return []
    value = found.group(1).strip()
    if value.lower() == "none":
        return []
    questions = script_utils.json_string_list(value)
    if questions is not None:
        return questions
    quoted = script_utils.one_line(value, UNREADABLE_QUOTE_LIMIT)
    return [f"the OPEN QUESTIONS line could not be read as a JSON list of strings: {quoted}"]


def has_plan_impact_block(report):
    # True when the report holds at least one PLAN-IMPACT record; a report the reader refuses holds none.
    try:
        records = plan_impact.read(report)
    except plan_impact.PlanImpactFormatError:
        return False
    return bool(records)


ENG_SPEC_MARKER_LINE = re.compile(r"^[ \t>*`_-]*RECOMMEND[*`_]*:[ \t]*/?eng-spec[*`_.]*[ \t]*$", re.M | re.I)


def recommends_eng_spec(report):
    # Only the marker line the coder packet names escalates; a mention of /eng-spec in free text does not.
    return bool(ENG_SPEC_MARKER_LINE.search(report))


def why_by_file(report):
    grouped = {}
    for match in re.finditer(r"^WHY:\s*`?(\S+?)`?(?::|\s+)(\d+-\d+)\s*[—-]+\s*(.+)$", report, re.M):
        grouped.setdefault(match.group(1), []).append({"lines": match.group(2), "note": match.group(3).strip()})
    return grouped


def finding_marker_lines(report, word, finding_count):
    """Finding number -> the first `<word> <n>: ...` line of the report that names it, for numbers that name a listed
    finding. `word` is the marker's words (`ALREADY APPLIED`); an `ALREADY APPLIED small <n>` line is no match."""
    pattern = re.compile(rf"\s*[-*]?\s*(?:\*\*|`)?{re.escape(word)} (\d+)(?:\*\*|`)?:")
    lines = {}
    for line in report.splitlines():
        match = pattern.match(line)
        if not match:
            continue
        number = int(match.group(1))
        if 1 <= number <= finding_count:
            lines.setdefault(number, line.strip())
    return lines


def already_applied_findings(report, finding_count):
    """Finding number -> the coder's `ALREADY APPLIED <n>: <where>` line, for the findings the coder reported as already
    in the tree, for numbers that name a listed finding."""
    return finding_marker_lines(report, ALREADY_APPLIED_MARKER, finding_count)


def behavior_lines(report):
    found = [m.group(1).strip() for m in re.finditer(r"^BEHAVIOR:\s*(.+)$", report, re.M)]
    return [line for line in found if line.lower() != "none"]
