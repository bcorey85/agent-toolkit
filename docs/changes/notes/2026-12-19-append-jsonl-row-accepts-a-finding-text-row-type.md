---
type: "Change"
change_type: "added"
title: "Append-jsonl-row accepts a finding_text row type"
description: "append-jsonl-row accepts a finding_text row type and writes it to finding-text.jsonl."
generated: {"by": "claude-code/claude-sonnet-5-5", "at": "2026-12-19T23:47:58-06:00"}
seq: 8
origin: "user"
kind: "fix"
components: ["script/append-jsonl-row"]
evidence: ["existing append-jsonl-row tests"]
watches: []
test: ""
---

## Change

append-jsonl-row accepts a finding_text row type. It appends the row to ~/.claude/finding-text.jsonl, or to the file named by FINDING_TEXT_FILE, and keeps the text field as a string. The test helpers in row_files.py and toolkit_paths.py point that file at a temporary path so tests never touch the real one.

## Evidence

The existing append-jsonl-row tests run with the new isolation in place.

## Result

A finding_text row lands in its own file and the other row types are unchanged.

## Watch

-

## Back-out

Revert the writer and the test isolation together. Rows already written stay in the local file.
