---
type: "Change"
change_type: "removed"
title: "Unused full-check receipt helpers are deleted"
description: "Helpers that only tests still called are gone from the full-check receipt and the targeted check."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-23T01:22:40-06:00"}
seq: 1
origin: "session-report"
kind: "fix"
components: ["script/full-check"]
evidence: ["caller scan"]
watches: []
test: ""
unmeasured: "Dead code: no caller ran it, so no run changes"
queue: "986"
---

## Change

Deleted, with no caller outside tests:

- `lib/full_check_receipt.py`: `check_run_ids`, `review_test_evidence`, `latest_targeted_evidence`, `targeted_tested_tree`, `run_tested_tree`, `rows_of_run_since` and `receipt_problem`.
- `review/full_check_targeted.py`: `targeted_setup_failed`, `targeted_no_result` and `_runs_targeted_check`, with the `launched_command` import and the re-export in `review/full_check.py`.

The `receipt_problem` calls in `test_full_check_receipt.py` and `test_base_comparison.py` now read `latest_receipt(...)[0]`, the value it returned. No expected value changed.

Left for later, because an open branch edits the file: `plan_criteria.labelled_ticket_criteria` (PR #146), and `script_state_io.frontmatter_value` with `_frontmatter_key_line`, re-exported in `lib/script_utils.py` (PR #149).

## Evidence

A caller scan over the toolkit, `~/dotfiles` and `~/agent-evals`, `getattr` and string uses included, found only tests calling these names.

## Result

No behavior changes.

## Watch

-

## Back-out

Revert this branch's merge.
