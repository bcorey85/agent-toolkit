---
type: "Change"
change_type: "fixed"
title: "Collapse one landing attempt"
description: "land_lane.py runs one landing attempt through a single object that holds its fixed inputs, with no change in behavior."
generated: {"by": "claude-code/gpt-6.3-astra", "at": "2026-12-17T00:00:00-06:00"}
seq: 2
origin: "session-report"
kind: "fix"
components: ["script/land-lane"]
evidence: ["existing landing tests unchanged", "inventory of 52 landing checks compared before and after"]
watches: []
test: ""
queue: "782"
---

## Change

One landing attempt now binds its lane, main checkout, remote and base once, and the PR lookup, main-checkout check, merged-PR completion, publication and merge confirmation read them from that object instead of receiving them through thin helpers. The two PR polls share one bounded schedule, and both merge-conflict reads use one helper. Every check still runs at its old point, reads its state fresh, and raises the same errors.

## Evidence

The existing landing tests run unchanged. Each of the 52 checks in the landing inventory was compared with the original script for outcome, order, repetition, Git commands, callbacks and error boundaries.

## Result

No behavior change. The script's command line, functions used by other scripts, exit codes, output and rerun lines are the same.

## Watch

-

## Back-out

Revert this change.
