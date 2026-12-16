---
type: "Change"
change_type: "fixed"
title: "Landing a checked PR no longer requires moving a shared or pinned checkout"
description: "Verified agent-evals PRs can land over peer edits and agent-toolkit PRs can land with main detached. A failed local sync after a confirmed PR merge reports the checkout without failing the landing."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-15T23:16:22-06:00"}
seq: 7
origin: "session-report"
kind: "fix"
components: ["script/land-lane", "script/merge-gate"]
evidence: ["tests"]
watches: []
test: ""
queue: "750"
---

## Change

`claude/.claude/scripts/tools/land_lane.py` and `claude/.claude/scripts/tools/merge_gate.py` use the verified PR repository to decide whether an overlapping agent-evals edit on the base or a detached agent-toolkit checkout blocks publication. The merge still runs from the checked lane. After confirmation both commands warn instead of moving an unsafe checkout, use fast-forward only without autostash on a clean tracking checkout, and report local pull failures separately from the successful merge. Direct pushes retain their previous failure exits.

## Evidence

Existing landing and merge gate tests, plus real Git walks with the linked-PR fixture and stub GitHub responses. The baseline reproduced the detached refusal, a diverged checkout exiting 128 after publication and autostash changing the index when staged and unstaged edits cancelled.

## Result

A detached pin and overlapping peer edits retained HEAD, index, and file contents. Divergence produced a warning and exit zero. A clean checkout advanced. The gate also resumed a confirmed PR without moving the pin. A PR URL from another repository was refused.

## Watch

-

## Back-out

Revert the landing changes together to restore the former main checkout requirements.
