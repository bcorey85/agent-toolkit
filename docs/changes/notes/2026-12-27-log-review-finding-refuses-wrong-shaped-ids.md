---
type: "Change"
change_type: "fixed"
title: "log-review-finding refuses wrong-shaped finding_id and run_id values"
description: "Passing a doubled prefix such as finding_id=finding_id=<hex> or any non-hex id now exits 1 with the expected form instead of writing an unjoinable row."
generated: {"by": "antigravity/gemini-neon", "at": "2026-12-27T21:30:00-06:00"}
seq: 12
origin: "session-report"
kind: "fix"
queue: "1085"
components: ["script/log-review-finding"]
evidence: ["one malformed row", "reproduction"]
test: "tests/scripts/test_log_review_finding.py::TestAuditRowTest.test_wrong_shaped_finding_or_run_id_is_refused_and_no_row_is_sent"
watches: []
---

## Change

- `claude/.claude/skills/review/log-review-finding`: `fold_writer_special_values` now checks `finding_id` and `run_id` against `^[0-9a-f]{8,64}$` as each argument is read, refusing any other value (such as `finding_id=finding_id=<hex>`) with exit 1 and an error naming the expected form.

## Evidence

A caller pasted `finding_id=<hex>` into `finding_id=`, writing a row whose `finding_id` never joined its ask row. All real ids written by toolkit scripts are 16- to 64-character lowercase hex strings.

## Result

Malformed `finding_id=` and `run_id=` values fail before any row is written, including under `--check`.

## Watch

Nothing.

## Back-out

Revert the commit.
