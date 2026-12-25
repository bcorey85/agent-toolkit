"""close_pass_boxes.py: a plan's close-pass phases and their open criteria boxes.
Owner of which boxes a close pass counts. Import it; never read those boxes another way."""

import plan_format
import script_utils

CLOSE_PASS_SKILL = plan_format.CLOSE_PASS_SKILL


def close_pass_phases(plan_lines, name="plan"):
    """The Phase Status entries (done and open, not moved) whose closing skill is `/close-branch`, each as the entry
    dict plus a "section" key. A plan that does not parse raises PlanFormatError with the parser's `name:line:` text."""
    parsed = plan_format.parse_plan_with_closing_phases(plan_lines)
    if parsed["failures"]:
        first = parsed["failures"][0]
        raise plan_format.PlanFormatError(f"{name}:{first['line']}: {first['detail']}")
    phases = []
    for entry in parsed["entries"]:
        if entry["moved"] or entry["closing"] != CLOSE_PASS_SKILL:
            continue
        phases.append({**entry, "section": parsed["sections"][entry["number"]]})
    return phases


def open_criteria_boxes(plan_lines, entry):
    """(1-based file line, text) of each top-level unticked box in the entry's section that is not N/A or none, not
    deferred (CI-verified, human-only, Agent-run) and not under a Manual Verification heading. Text inside a code
    fence is not read."""
    section = entry["section"]
    fenced = script_utils.fenced_line_indexes(plan_lines)
    manual_level = None
    boxes = []
    for index in range(section["start"], section["end"]):
        if index in fenced:
            continue
        line = plan_lines[index]
        heading = script_utils.MARKDOWN_HEADING.match(line)
        if heading:
            heading_marks = heading.group(1)
            manual_level = plan_format.manual_level_after(manual_level, line, len(heading_marks))
            continue
        if line.strip() == "---":
            manual_level = None
            continue
        if manual_level is not None:
            continue
        box = plan_format.LIST_ENTRY.match(line)
        if not box or box.group(1) != " ":
            continue
        text = box.group(2).strip()
        if plan_format.runs_no_command(f"- [ ] {text}"):
            continue
        boxes.append((index + 1, text))
    return boxes


def open_boxes_of_ticked_phase(plan_lines, number, name="plan"):
    """Counted open boxes of a ticked close pass, or None if the phase is not a ticked close pass."""
    for entry in close_pass_phases(plan_lines, name=name):
        if entry["number"] == number and entry["done"]:
            return open_criteria_boxes(plan_lines, entry)
    return None
