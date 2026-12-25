---
type: "Change"
change_type: "removed"
title: "The branch row no longer reports a full check that nothing records"
description: "Every branch row since 2.0.0 said full_check null and named it as failed, because the script that wrote the receipt is gone; the field and its reader are deleted."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T01:57:50-06:00"}
seq: 1
origin: "session-report"
kind: "fix"
components: ["script/log-branch-row"]
evidence: ["code read"]
watches: []
---

## Change

- `log_branch_row.py`: a branch row has no `full_check` field any more, and no failure line about it.
- `full_check_receipt.py`: the receipt of a full check, its writers and its readers are deleted. The tree fingerprints and the record of a phase's targeted check stay.

## Evidence

2.0.0 deleted the script that wrote the receipt. Since then the reader found none, so every new row said `full_check: null` and named `full_check` under `failed`.

## Result

A row lists only sources that really failed. Rows written before keep their field. Not measured.

## Watch

Nothing.

## Back-out

Revert the commit. The field stays null until something writes a receipt again.
