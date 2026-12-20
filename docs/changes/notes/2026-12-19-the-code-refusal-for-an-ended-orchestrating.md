---
type: "Change"
change_type: "fixed"
title: "The /code refusal for an ended orchestrating session names the re-point command"
description: "phase_start.py's refusal for a lane whose orchestrating session ended says so and prints the lanes.py set-orchestrator command."
generated: {"by": "claude-code/claude-sonnet-5-5", "at": "2026-12-19T17:36:29-06:00"}
seq: 5
origin: "session-report"
kind: "fix"
components: ["script/phase-start", "script/lanes"]
evidence: ["tests/scripts/test_phase_start.py", "tests/scripts/test_lanes.py"]
watches: []
test: "tests/scripts/test_phase_start.py::PhaseStartTest.test_a_new_run_whose_orchestrator_has_ended_names_the_re_point_command_for_the_lane"
queue: "812"
asked: "2026-12-19: user asked for every queued non-bench item fixed, #811 and #812 included, and approved this line directly."
---

## Change

`/code` phase_start's refusal for a lane whose orchestrating session has ended or was renamed now says so, marks the lane's own session, and prints `lanes.py set-orchestrator <lane> <session>`. `lanes.py set-orchestrator` refuses the lane's own session.

## Evidence

The new phase_start and lanes tests pass with the existing tests.

## Result

A lane whose orchestrator is gone can re-point `reports_to` to a live session and start a /code run.

## Watch

-

## Back-out

-
