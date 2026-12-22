#!/usr/bin/env python3
"""deferred_findings.py: print the deferred-findings queue of the current repo and branch from review-findings.jsonl.

Reads REVIEW_FINDINGS_FILE (default ~/.claude/review-findings.jsonl), takes the newest row per finding_id,
and prints rows still at `actioned == "deferred"` for the current git checkout's repo and branch.
Descriptions come from `row["desc"]` or FINDING_TEXT_FILE (default ~/.claude/finding-text.jsonl) by finding_id.
"""

import os
import pathlib
import sys

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent.parent / "lib")]
import script_utils
from review_findings_file import finding_text_path, findings_path


def read_deferred_rows(path, repo, branch):
    latest_by_id = {}
    ordered_ids = []
    anonymous = []
    for row in script_utils.read_jsonl(path):
        if (
            not isinstance(row, dict)
            or row.get("kind") != "finding"
            or row.get("repo") != repo
            or row.get("branch") != branch
        ):
            continue
        finding_id = row.get("finding_id")
        if finding_id:
            if finding_id not in latest_by_id:
                ordered_ids.append(finding_id)
            latest_by_id[finding_id] = row
        else:
            anonymous.append(row)
    latest_rows = [latest_by_id[fid] for fid in ordered_ids] + anonymous
    return [row for row in latest_rows if row.get("actioned") == "deferred"]


def read_finding_texts(path):
    if not path.is_file():
        return {}
    texts = {}
    for row in script_utils.read_jsonl(path):
        if not isinstance(row, dict):
            continue
        finding_id = row.get("finding_id")
        text = row.get("text")
        if finding_id and isinstance(text, str) and text.strip():
            texts[finding_id] = script_utils.one_line(text)
    return texts


def main():
    top = script_utils.repo_root(os.getcwd())
    if not top:
        print("deferred: not inside a git repository")
        return 0
    branch = script_utils.current_branch(top)
    if not branch:
        print("deferred: detached HEAD")
        return 0
    repo = script_utils.repo_name(top)
    path = findings_path()
    if not path.is_file():
        print("deferred: none (no review-findings.jsonl)")
        return 0
    rows = read_deferred_rows(path, repo, branch)
    if not rows:
        print(f"deferred: none for {repo}@{branch}")
        return 0
    texts = read_finding_texts(finding_text_path())
    print("# deferred")
    for row in rows:
        finding_id = str(row.get("finding_id") or "")
        raw_desc = row.get("desc") or texts.get(finding_id) or ""
        desc = script_utils.one_line(str(raw_desc)) if raw_desc else ""
        cols = [
            finding_id or str(row.get("date") or ""),
            str(row.get("gate") or ""),
            str(row.get("class") or ""),
            str(row.get("file") or ""),
            str(row.get("line") or ""),
            desc,
        ]
        print("\t".join(cols))
    return 0


if __name__ == "__main__":
    sys.exit(main())
