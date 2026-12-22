---
type: "Change"
change_type: "fixed"
title: "One matcher ties a loop-end finding to a file and line"
description: "A line with one fixed and one skipped finding no longer logs the escape as fixed or replies Fixed to its Aikido comment."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T08:19:56-06:00"}
seq: 3
origin: "session-report"
kind: "fix"
components: ["script/reflect-rows", "script/log-escape"]
evidence: ["user report"]
watches: []
test: "tests/scripts/test_log_escape.py::LogEscapeTest.test_a_skipped_finding_on_a_line_with_a_fixed_one_is_not_stored_as_fixed"
queue: "952"
---

## Change

`lib/loop_end.py` owns the match of loop-end findings to a file and line, for the reflect outcomes, the pre-credit escape and the Aikido reply. A matching title narrows several findings; those left count only when they agree on status and `ruled_by`. The Aikido reply reports a mixed result when the findings on that line ended differently, and it no longer cuts a path at a space.

## Evidence

user report

## Result

A fixed finding no longer marks a different, unfixed finding on the same line as fixed.

## Watch

-

## Back-out

Revert this change.
