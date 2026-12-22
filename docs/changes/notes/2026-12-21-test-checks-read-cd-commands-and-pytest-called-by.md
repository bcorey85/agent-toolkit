---
type: "Change"
change_type: "fixed"
title: "Test checks read cd commands and pytest called by its path"
description: "The targeted check drops deleted files after a cd, and pytest called by its path counts as a test run."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-21T22:04:44-06:00"}
seq: 11
origin: "session-report"
kind: "fix"
components: ["script/full-check", "script/coder-gate"]
evidence: ["census"]
watches: []
test: ""
queue: "923"
asked: "2026-12-21: found in the live check of #915, which the user asked to have fixed before morning; it causes the same reruns"
---

## Change

The targeted check removes deleted files from commands that start with `cd`: the test for that form never matched. `check_scope.pytest_invocation` also reads a path such as `.venv/bin/pytest` as pytest, so the hand-back gate can retry only its failed tests. The Python runner that gate commands use is chosen as before.

## Evidence

census

## Result

Not measured yet.

## Watch

-

## Back-out

Revert the change.
