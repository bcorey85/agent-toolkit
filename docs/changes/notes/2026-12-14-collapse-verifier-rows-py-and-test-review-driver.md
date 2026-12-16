---
type: "Change"
change_type: "changed"
title: "Collapse verifier_rows.py and test_review_driver.py below 800 lines"
description: "Extract verifier state and row logging into verifier_rows_store.py and split test_review_driver.py into focused credit and base-commit modules so all files stay under 800 lines."
generated: {"by": "antigravity/gemini-4-neon", "at": "2026-12-14T22:49:58-06:00"}
seq: 8
origin: "session-report"
kind: "fix"
components: ["script/verifier-rows"]
evidence: ["issue-681", "issue-682"]
watches: []
test: ""
queue: ["681", "682"]
---

## Change

Extracted state storage, review-finding row logging, checkpointing, and verdict credit checking from `claude/.claude/scripts/lib/verifier_rows.py` into `claude/.claude/scripts/lib/verifier_rows_store.py`, re-exporting all moved symbols from `verifier_rows.py` for full backward compatibility. Split `tests/scripts/test_review_driver.py` into `test_review_driver.py`, `test_review_driver_credit.py`, and `test_review_driver_base.py`, moving `driver_module` into `review_driver_test_support.py`, with identical test coverage and count.

## Evidence

Issues #681 and #682 flagged `verifier_rows.py` (839 LOC) and `test_review_driver.py` (1013 LOC) as exceeding the 800-line file-growth limit.

## Result

All modified and added files are strictly under 800 lines, `tests/lint.sh` passes, and all 151 tests across the affected suites pass with zero test count change.

## Watch

-

## Back-out

Inline `verifier_rows_store.py` back into `verifier_rows.py` and merge `test_review_driver_credit.py` and `test_review_driver_base.py` back into `test_review_driver.py`.
