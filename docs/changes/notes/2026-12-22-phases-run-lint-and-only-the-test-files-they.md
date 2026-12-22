---
type: "Change"
change_type: "changed"
title: "Phases run lint and only the test files they changed"
description: "The hand-back gate and the phase check run lint on the changed files and only the test files the phase changed or added; plan test commands wait for the close."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T08:12:17-06:00"}
seq: 2
origin: "user"
kind: "user-rule"
components: ["skill/code", "script/coder-gate", "skill/coder-core", "script/full-check"]
evidence: ["user rule", "procedure run"]
watches: []
asked: "2026-12-22: the user asked again that phases only test code that changed (#939)"
queue: "939"
---

## Change

`coder_gate.py set --phase` derives its commands from the diff at hand-back, as the phase check does. Both run lint on the changed files and the test files the phase changed or added. A changed Rust file runs its crate's unit tests, and a changed Go file its package's tests. No plan test command runs in a phase: each is named as left for the close. A phase in which no test ran says so and names the changed code files. A listed lint command that names folders runs on the changed files inside them; one that cannot be narrowed safely runs as written and is named. Type checks and clippy are unchanged. The gate denies when the phase's base commit cannot be resolved.

## Evidence

r1-T12 Phase 3 ran the same 1,194 tests five times, four on unchanged code. The gate and the phase check both took the plan's folder command as targeted because it had a label.

## Result

On a copy of the r1-T12 Phase 3 tree the phase check exits 0 in 37 to 65 seconds and runs 70 tests. The plan's wide test command alone took 438 seconds there.

## Watch

-

## Back-out

-
