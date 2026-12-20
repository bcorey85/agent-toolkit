---
type: "Change"
change_type: "fixed"
title: "The /code gate accepts the repo's declared quality check as written"
description: "coder_gate.py set accepts the repo's declared quality check as written, and gate_commands.py prints a phase-listed command equal to it."
generated: {"by": "claude-code/claude-sonnet-5-5", "at": "2026-12-19T17:26:05-06:00"}
seq: 4
origin: "session-report"
kind: "fix"
components: ["script/coder-gate", "script/gate-commands", "script/local-check", "script/full-check"]
evidence: ["tests/scripts/test_coder_gate.py", "tests/scripts/test_gate_commands.py"]
watches: []
test: "tests/scripts/test_coder_gate.py::CoderGateEnvironmentTests.test_set_accepts_the_local_declared_quality_check_and_still_refuses_other_whole_commands"
queue: "811"
asked: "2026-12-19: user asked for every queued non-bench item fixed, #811 and #812 included, and approved this line directly."
---

## Change

`coder_gate.py set` accepts the repo's declared quality check as written: the CLAUDE.local.md entry, else the repo CLAUDE.md line, including a `&&` chain of the repo's own scripts. Other whole commands are still refused, and the refusal names the declared check as accepted when passed as written. `gate_commands.py` prints a phase-listed Automated Verification command equal to the declared check, once and last. The declaration readers moved from `full_check_base.py` into `lib/local_check.py`, which `full_check_base.py` now calls. To keep `coder_gate.py` and its two test files from growing past the line limit, the module docstring drops prose that restated code (the setup-fault conditions now point to `check_output`), and the tests share their subprocess and fixture setup; no behavior or test changes.

## Evidence

The new set and gate_commands tests pass with the existing gate tests.

## Result

A /code run can register the repo's full quality check as its gate and go through the review loop.

## Watch

-

## Back-out

-
