---
type: "Change"
change_type: "changed"
title: "The close runs the changed parts' checks once, last, with the repo's commands"
description: "The close and the review loop run tests, lint and types of the changed parts once after the last fix, with the repo's own commands."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-24T16:45:25-06:00"}
seq: 11
origin: "user"
kind: "user-rule"
components: ["skill/close-branch", "shared/review-loop", "agent/plan-verifier"]
evidence: ["user-rule", "unproven"]
watches: []
asked: "2026-12-24: make the close of a branch cost less time and money with the same review quality"
unmeasured: "No full close has run on the new text; real runs before and after are still to come."
---

## Change

Gone from the close: the full check script, the plan command runner and its records and verdicts, the reading of a CI job as proof, the first criteria read, and the tests run beside the fix review. Order: review rounds, fixes, one criteria reader, its gaps fixed, then the checks as the last step. A command the checks already cover is not run again, a cached answer counts, and the repo CI runs the whole suite; with no CI the last message says it was not run. `close_commands.py` and `close_proof.py` are deleted.

## Evidence

Two real runs: the close was more than half of each run.

## Result

The close and the review loop run tests, lint and types of the changed parts once after the last fix, with the repo's own commands.

## Watch

Review escapes, naming drift and reflect findings on branches closed this way.

## Back-out

Revert the commit that carries this note.
