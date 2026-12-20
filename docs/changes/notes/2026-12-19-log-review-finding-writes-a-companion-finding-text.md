---
type: "Change"
change_type: "added"
title: "Log-review-finding writes a companion finding_text row"
description: "log-review-finding writes one finding_text row, with the finding's full text, beside each finding row that carries desc."
generated: {"by": "claude-code/claude-sonnet-5-5", "at": "2026-12-19T23:49:45-06:00"}
seq: 9
origin: "user"
kind: "fix"
components: ["script/log-review-finding", "script/append-jsonl-row"]
evidence: ["tests/scripts/test_log_review_finding.py"]
watches: []
test: ""
---

## Change

After a finding row is written, log-review-finding writes one finding_text row to ~/.claude/finding-text.jsonl, or to the file FINDING_TEXT_FILE names. The row carries the same finding_id, the plain file and line, gate, class, level, rule_id and the desc as text. It is written only when the finding carries desc and the telemetry switch is on. The finding row never holds desc.

## Evidence

Three logger tests: a finding with desc writes a text row whose id, file and text match; a finding with no desc writes no text row; a finding with the switch off writes no text row.

## Result

Every finding logged with desc has its text in a stream joined to review-findings.jsonl by finding_id. Callers that pass no desc log as before.

## Watch

-

## Back-out

Remove the text-row block from log-review-finding. Rows already written stay in the local file.
