---
type: "Change"
change_type: "fixed"
title: "The collapse check ignores splits that shrink after restoring moved lines"
description: "A shrinking split no longer blocks landing or opens collapse issues for the source and its new file."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-15T22:48:21-06:00"}
seq: 6
origin: "session-report"
kind: "fix"
components: ["script/merge-gate"]
evidence: ["tests"]
watches: []
test: "tests/scripts/test_merge_gate_checks.py::MergeGateChecksTest.test_a_shrinking_split_lands_without_collapse_queue_writes"
queue: "747"
---

## Change

`claude/.claude/scripts/lib/file_growth.py` rejects negative net growth after counting moved lines back toward the source. Only flagged sources can pass churn and moved lines to a new file. Pure moves and positive growth keep their existing checks.

## Evidence

The merge gate CLI regression moves 801 lines to a new file and deletes 17 more. Before the fix the gate recorded two issues and refused to land.

## Result

The same split landed with no queue writes. All 65 merge gate check and concentration tests passed.

## Watch

-

## Back-out

Revert the negative-growth guard and its regression together.
