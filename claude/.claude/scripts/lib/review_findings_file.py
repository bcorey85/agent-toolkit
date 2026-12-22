"""review_findings_file.py: paths of the local review-findings and finding-text streams."""

import os
import pathlib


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
