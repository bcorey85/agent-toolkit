---
type: "Change"
change_type: "fixed"
title: "Separate PR observations from permission to land"
description: "Landing distinguishes open PRs from confirmed merges. The merge gate keeps its existing recording points."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-20T10:11:54-06:00"}
seq: 7
origin: "user"
kind: "fix"
components: ["script/lane-pr", "script/land-lane", "script/merge-gate"]
evidence: ["test run"]
watches: []
test: ""
queue: "857"
---

## Change

`claude/.claude/scripts/tools/lane_pr.py` identifies a local remote, a missing PR, an open PR or a merge at the checked-out head. `claude/.claude/scripts/tools/land_lane.py` compares fresh authorization with the tested PR before publication. Confirmation needs no issue lookup and cannot replace the published SHA. `claude/.claude/scripts/tools/merge_gate.py` checks for a pause under lock on every publication attempt, including retries that reach publication.

## Evidence

Test run: 176 existing landing, PR, hook, gate and revert tests passed in seven files. Changed-file lint passed.

## Result

The gate records a published PR under lock before confirmation. Direct pushes still enter gate history at finish after the CI watch, including when the finish lock times out. Resuming cleanup writes no new merge record.

## Watch

-

## Back-out

Restore the three landing scripts together.
