---
type: "Change"
change_type: "removed"
title: "The scripts no lean run calls are removed"
description: "The scripts and verbs no run calls once both lean cuts are joined are gone."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-24T17:02:02-06:00"}
seq: 19
origin: "user"
kind: "user-rule"
components: ["skill/code", "skill/close-branch"]
evidence: ["user rule"]
watches: []
asked: "2026-12-24: cut command guessing and the scripts behind the build and close steps; delete first and put nothing in its place"
unmeasured: "Removal of code with no caller; no round has run on it."
---

## Change

Removed: `review/full_check.py` and the modules only it used, the `check` verb of `code/code_wait.py`, the `tick` verb of `code/plan_edit.py`, the recap-line check of `code/concentration.py`, and close-branch's reading of `quality-read.md` from the run folder. Their tests went with them.

## Evidence

No hook, script or skill calls them.

## Result

Not measured. `lib/full_check_receipt.py` stays because registered hooks import it, though no script writes a receipt now.

## Watch

-

## Back-out

Revert the commit.
