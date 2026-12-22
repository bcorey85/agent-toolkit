---
type: "Change"
change_type: "fixed"
title: "A resume keeps the close recap that still describes the tree"
description: "phase_start.py no longer renames close-recap.md; plan_edit.py tick refuses a recap older than a review loop's state."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-22T07:57:40-06:00"}
seq: 2
origin: "session-report"
kind: "fix"
components: ["script/phase-start", "script/plan-edit"]
evidence: ["reproduced in a scratch repo"]
watches: []
test: "tests/scripts/test_plan_edit.py::PlanEditAndRelayCountsTests.test_resumed_close_pass_keeps_its_recap_until_a_later_review_loop"
asked: "2026-12-22: the user picked the /code resume bugs (#942, #944, #946, #947) to fix, from a list that described each one"
queue: "947"
---

## Change

The rename of close-recap.md on every phase start is removed. The tick still refuses a recap older than phase.json, and now also one older than a review loop state file.

## Evidence

A resume that only had to finish a close failed the tick with "lacks close-recap.md".

## Result

A same-run resume ticks on its existing recap. A later review loop needs a new recap.

## Watch

-

## Back-out

Revert the commit.
