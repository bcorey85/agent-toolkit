---
type: "Change"
change_type: "fixed"
title: "Confirm a published PR without requiring its issue to stay open"
description: "When the queue issue closes before GitHub reports the merge, confirmation keeps polling for the exact published PR."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-15T23:16:23-06:00"}
seq: 8
origin: "session-report"
kind: "fix"
components: ["script/land-lane", "script/merge-gate"]
evidence: ["tests"]
watches: []
test: ""
queue: "750"
---

## Change

`claude/.claude/scripts/tools/land_lane.py` still requires the active claim and repository policy before publication. After publication, it checks the verified repository, base, exact PR URL, tested head and merged state instead of asking the closed issue to authorize the change again. Both landing commands use this confirmation.

## Evidence

Existing landing tests and a walk through the linked-PR fixture with delayed confirmation, a permanently open PR and a mismatched merged head. The GitHub stub logs the sequence of issue and PR reads.

## Result

The two pre-publication issue checks remained. A stale open PR response no longer caused a third issue read; the matching merged response allowed cleanup. A permanently open PR or a mismatched head still failed and retained the remote lane.

## Watch

-

## Back-out

Revert the change to restore claim validation during confirmation.
