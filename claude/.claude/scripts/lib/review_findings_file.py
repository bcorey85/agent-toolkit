"""review_findings_file.py: paths and shared readers of the local review-findings and finding-text streams."""

import os
import pathlib

import script_utils


def findings_path():
    override = os.environ.get("REVIEW_FINDINGS_FILE")
    if override:
        return pathlib.Path(override)

    return pathlib.Path(os.environ.get("HOME", str(pathlib.Path.home()))) / ".claude" / "review-findings.jsonl"


def finding_text_path():
    override = os.environ.get("FINDING_TEXT_FILE")
    if override:
        return pathlib.Path(override)

    return pathlib.Path(os.environ.get("HOME", str(pathlib.Path.home()))) / ".claude" / "finding-text.jsonl"


def latest_findings(rows, kind):
    """The newest row of each finding id among the rows of `kind`; a row with no id stands for itself."""
    latest = {}
    for index, row in enumerate(row for row in rows if row.get("kind") == kind):
        latest[row.get("finding_id") or f"row-{index}"] = row
    return list(latest.values())


def stored_finding_texts(path):
    """{finding id: its text as stored}, blank texts left out."""
    if not path.is_file():
        return {}
    texts = {}
    for row in script_utils.read_jsonl(path):
        if not isinstance(row, dict):
            continue
        finding_id = row.get("finding_id")
        text = row.get("text")
        if finding_id and isinstance(text, str) and text.strip():
            texts[finding_id] = text
    return texts


def read_finding_texts(path):
    return {finding_id: script_utils.one_line(text) for finding_id, text in stored_finding_texts(path).items()}


def read_finding_titles(path):
    """{finding id: the first line of its text}, which leaves the detail out."""
    return {finding_id: text.strip().splitlines()[0] for finding_id, text in stored_finding_texts(path).items()}
