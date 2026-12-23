"""verifier_report.py: parse a plan-verifier markdown report into verdict rows, collapsing split labels."""

import re

from markdown_spans import unwrap_leading_span
from plan_format import AC_REFERENCE
from review_row_vocab import LEVEL_KEY, RULE_ID_KEY

WAITING = "waiting"
VERDICTS = ("done", "partial", "missing", "failed-check", "needs-manual", "overridden", WAITING)
VERDICT_SEVERITY = {
    "missing": 7,
    "failed-check": 6,
    "partial": 5,
    WAITING: 4,
    "needs-manual": 3,
    "overridden": 2,
    "done": 1,
}
VERDICT_HEAD = re.compile(r"^[\s*_`]*(" + "|".join(map(re.escape, VERDICTS)) + r")\b(.*)$", re.I)
NO_SIGNOFF = re.compile(r"\b(?:no\s+sign-?off|unsigned|none|missing)\b", re.I)
FILE_LINE_REF = re.compile(r"`?([A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)+\.[A-Za-z0-9]+):(\d+)(?:-\d+)?`?")
TABLE_SEP = re.compile(r"^\|?(?:\s*:?-{2,}:?\s*\|)+\s*$")
HEADING = re.compile(r"^\s*#{2,4}\s+(.+?)\s*$")
SPLIT_LABEL = re.compile(r"^([\s*_`]*)(Ticket\s*#\d+|AC\d+)([a-z])(?=\b|[:.\s\)\]-])", re.I)
AC_BULLET = re.compile(r"^\s*(?:[-*]\s+)?[*_`]*([^*_`:\s\-\u2014]+)[*_`]*\s*[:\-\u2014]\s*(.+)$")
NO_REPORTED_EVIDENCE = "_no_reported_evidence"
FAILED_AUTO = re.compile(r"^\s*[-*]\s+automated:\s*`([^`]+)`\s*(?:\u2192|->)\s*\u2717\s*(.*)$", re.I)
NA_MARKER = re.compile(r"\bN/A\s*(?:\u2014|--|-)\s*no\s+criteria\s+in\s+scope\b", re.I)


def _split_table_cells(line):
    stripped = line.strip()
    if not stripped.startswith("|"):
        return None
    inner = stripped[1:-1] if stripped.endswith("|") else stripped[1:]
    return [cell.strip() for cell in re.split(r"(?<!\\)\|", inner)]


def _extract_file_line(text):
    match = FILE_LINE_REF.search(text or "")
    if not match:
        return "", 0
    return match.group(1), int(match.group(2))


def _parse_verdict_cell(raw_cell, line_no):
    match = VERDICT_HEAD.match(raw_cell.strip())
    if not match:
        raise ValueError(f"report line {line_no}: unrecognized verdict {raw_cell!r}")
    verdict = match.group(1).lower()
    tail = match.group(2).strip(" *_`()-\u2014:")
    signoff = ""
    if verdict == "overridden" and tail and not NO_SIGNOFF.search(tail):
        signoff = tail
    return verdict, signoff


def _section_lines(lines, target_title):
    in_section = False
    found = []
    for index, line in enumerate(lines, 1):
        heading = HEADING.match(line)
        if heading:
            in_section = heading.group(1).lower().startswith(target_title)
            continue
        if in_section:
            found.append((index, line))
    return found


def _parse_verdict_table(lines):
    rows = []
    for line_no, line in _section_lines(lines, "verdicts"):
        if TABLE_SEP.match(line.strip()):
            continue
        cells = _split_table_cells(line)
        if not cells or len(cells) < 2:
            continue
        if cells[0].lower() in ("source item", "item", "criterion"):
            continue
        verdict, signoff = _parse_verdict_cell(cells[1], line_no)
        evidence = " | ".join(cells[2:]).strip() if len(cells) > 2 else ""
        file_path, line_num = _extract_file_line(evidence)
        row = {"item": cells[0], "verdict": verdict, "file": file_path, "line": line_num, "evidence": evidence}
        if signoff:
            row["signoff"] = signoff
        rows.append(row)
    return rows


def _ac_bullet(line, declared_ids):
    bullet = AC_BULLET.match(line)
    if not bullet:
        return None
    ac_id = bullet.group(1)
    reference = AC_REFERENCE.fullmatch(ac_id)
    if not reference or (not reference["number"].isdigit() and ac_id not in declared_ids):
        return None
    return ac_id, bullet.group(2).strip()


def _parse_ac_section(lines, covered_ids, declared_ids):
    rows = []
    for _line_no, line in _section_lines(lines, "acceptance criteria"):
        bullet = _ac_bullet(line, declared_ids)
        if not bullet:
            continue
        ac_id, body = bullet
        if ac_id in covered_ids:
            continue
        lower = body.lower()
        if "missing" in lower:
            verdict = "missing"
        elif lower.startswith(WAITING):
            verdict = WAITING
        elif lower.startswith("manual"):
            verdict = "needs-manual"
        elif lower.startswith("covered"):
            verdict = "done"
        else:
            continue
        file_path, line_num = _extract_file_line(body)
        rows.append(
            {"item": f"{ac_id}: {body}", "verdict": verdict, "file": file_path, "line": line_num, "evidence": body}
        )
        covered_ids.add(ac_id)
    return rows


def _parse_failed_checks(lines):
    rows = []
    for _line_no, line in _section_lines(lines, "evidence"):
        match = FAILED_AUTO.match(line)
        if match:
            cmd, output = match.group(1).strip(), match.group(2).strip()
            rows.append({"item": cmd, "verdict": "failed-check", "file": "", "line": 0, "evidence": output})
    return rows


def has_signoff(row):
    return bool(str(row.get("signoff") or "").strip())


def _collapse_rank(row):
    verdict = row["verdict"]
    if verdict == "overridden" and not has_signoff(row):
        return VERDICT_SEVERITY["missing"]
    return VERDICT_SEVERITY[verdict]


def _merge_split_rows(group, base_label):
    worst = max(group, key=_collapse_rank)
    file_path = worst.get("file") or next((r.get("file", "") for r in group if r.get("file")), "")
    line_num = (
        worst.get("line", 0) if worst.get("file") else next((r.get("line", 0) for r in group if r.get("file")), 0)
    )
    evidences = [r["evidence"] for r in group if r.get("evidence")]
    merged = {
        "item": f"{base_label}: " + "; ".join(r["item"] for r in group),
        "verdict": worst["verdict"],
        "file": file_path,
        "line": line_num,
        "evidence": "; ".join(evidences),
    }
    if merged["evidence"].strip() and not any(evidence.strip() for evidence in evidences):
        merged[NO_REPORTED_EVIDENCE] = True
    for key in (LEVEL_KEY, RULE_ID_KEY):
        if worst.get(key):
            merged[key] = worst[key]
    if worst["verdict"] == "overridden" and has_signoff(worst):
        merged["signoff"] = worst["signoff"]
    return merged


def collapse_split_labels(rows, declared_ids):
    """Collapse report-created splits, but keep criterion IDs declared by the criteria file."""
    buckets = {}
    order = []
    for row in rows:
        match = SPLIT_LABEL.match(row["item"])
        if not match:
            order.append(("single", row))
            continue
        split_id = match.group(2) + match.group(3)
        if AC_REFERENCE.fullmatch(split_id) and split_id in declared_ids:
            order.append(("single", row))
            continue
        base_label = re.sub(r"\s+", " ", match.group(2).strip())
        key = base_label.lower()
        if key not in buckets:
            buckets[key] = (base_label, [])
            order.append(("group", key))
        buckets[key][1].append(row)

    collapsed = []
    for kind, value in order:
        if kind == "single":
            collapsed.append(value)
        else:
            base_label, group = buckets[value]
            collapsed.append(_merge_split_rows(group, base_label))
    return collapsed


def _table_ac_ids(rows, declared_ids):
    items = " ".join(row["item"] for row in rows)
    covered = {
        f"AC{reference['number']}" for reference in AC_REFERENCE.finditer(items) if reference["number"].isdigit()
    }
    for row in rows:
        item = unwrap_leading_span(row["item"]).lstrip(" *_`")
        reference = AC_REFERENCE.match(item)
        if reference and not reference["number"].isdigit() and reference.group() in declared_ids:
            covered.add(reference.group())
    return covered


def parse_report_rows(text, declared_ids):
    """Parse a plan-verifier markdown report into verdict rows. Raises ValueError on unparseable verdicts
    or when a non-N/A report contains no verdict rows."""
    lines = text.splitlines()
    rows = _parse_verdict_table(lines)
    covered_ids = _table_ac_ids(rows, declared_ids)
    rows += _parse_ac_section(lines, covered_ids, declared_ids)
    rows += _parse_failed_checks(lines)
    rows = collapse_split_labels(rows, declared_ids)
    if not rows and NA_MARKER.search(text):
        return []
    if not rows:
        raise ValueError("report contains no parseable verdict rows under `### Verdicts`")
    return rows
