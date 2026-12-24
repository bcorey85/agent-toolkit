---
type: "Change"
change_type: "changed"
title: "A close runs at most two review rounds and offers no third"
description: "A close and a review loop run at most two review rounds and list what is still open."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-24T16:45:34-06:00"}
seq: 12
origin: "user"
kind: "user-rule"
components: ["skill/close-branch", "shared/review-loop"]
evidence: ["user-rule", "unproven"]
watches: []
asked: "2026-12-24: make the close of a branch cost less time and money with the same review quality"
unmeasured: "No full close has run on the new text; real runs before and after are still to come."
---

## Change

Round 2 reads the fixes; what it finds is fixed once with no further review, or listed. Gone: reviewing until nothing is left to fix, and the stop at a third review. No third round is offered.

## Evidence

Two real runs: the close was more than half of each run.

## Result

A close and a review loop run at most two review rounds and list what is still open.

## Watch

Review escapes, naming drift and reflect findings on branches closed this way.

## Back-out

Revert the commit that carries this note.
