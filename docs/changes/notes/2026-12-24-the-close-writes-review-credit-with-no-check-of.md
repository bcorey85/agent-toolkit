---
type: "Change"
change_type: "changed"
title: "The close writes review credit with no check of its own"
description: "loop_credit.py writes the credit row and judges nothing."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-24T16:42:36-06:00"}
seq: 9
origin: "user"
kind: "user-rule"
components: ["skill/close-branch", "shared/review-loop"]
evidence: ["user-rule", "unproven"]
watches: []
asked: "2026-12-24: make the close of a branch cost less time and money with the same review quality"
unmeasured: "No full close has run on the new text; real runs before and after are still to come."
---

## Change

`loop_credit.py record` takes the repo, the base, the scope and the reviewers, and writes the row. Gone: the loop-end reason, the full-check receipt, the reviewed-tree comparison, the criteria and close-run checks, the CI handoff and `round_cap_coverage.py`. A close with open findings writes the row too, so a later defect still counts as a review escape.

## Evidence

Two real runs: the close was more than half of each run.

## Result

loop_credit.py writes the credit row and judges nothing.

## Watch

Review escapes, naming drift and reflect findings on branches closed this way.

## Back-out

Revert the commit that carries this note.
