---
type: "Change"
change_type: "changed"
title: "A denied hand-back retries its failing tests first"
description: "After a denial the hand-back gate runs the failed tests before any stored command."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-21T21:32:15-06:00"}
seq: 9
origin: "user"
kind: "fix"
components: ["script/coder-gate"]
evidence: ["census"]
watches: []
test: "tests/scripts/test_coder_gate_runs.py::FailedTestsFirstTests.test_a_still_failing_test_denies_without_running_the_other_commands"
queue: "915"
asked: "2026-12-21: the user asked for the test checks that keep rerunning (#915) to be fixed before morning"
---

## Change

A denial now stores the failed tests that the runner lets the gate name (Django, `-m unittest` with labels, pytest). The next hand-back runs only those first. While one still fails by name, the gate denies and runs no other stored command. Otherwise every stored command runs in full, so a pass still rests on a full run.

## Evidence

census

## Result

Not measured yet.

## Watch

-

## Back-out

Revert the change; the stored list lives in the gate file, which `clear` deletes.
