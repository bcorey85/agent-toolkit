---
type: "Change"
change_type: "changed"
title: "A check with no result exits 3"
description: "A targeted check that times out or is stopped exits 3, never as a failed check, and leaves no suite running."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-21T21:42:38-06:00"}
seq: 10
origin: "user"
kind: "fix"
components: ["script/full-check", "script/review-core", "shared/review-loop"]
evidence: ["census"]
watches: []
test: "tests/scripts/test_targeted_review_check.py::PutBackTest.test_a_timed_out_check_exits_3_and_leaves_no_evidence"
queue: "915"
---

## Change

`full_check.py --targeted` exits 3 when a step or the deadline times out, a stop signal kills a suite or the check, or the wait for another targeted check of the repo runs out. A stop kills the running suite's process group and puts back the clean tracked files the suite deleted. A base run with no result stores no row. The review loop runs the command once more, then ends with `check_no_result` and spends no fix pass.

## Evidence

census

## Result

Not measured yet.

## Watch

-

## Back-out

Revert the change.
