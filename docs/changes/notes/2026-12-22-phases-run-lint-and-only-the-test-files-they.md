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
asked: "2026-12-22T07:38:01-06:00: the user approved phases running lint and only the test files they changed, with the plan's test commands once at the close (#939); at 07:58 the user approved lint on the changed files only"
proof: ["2026-12-22: `coder_gate.py set --phase` then `coder_gate.py finish` on a clone of the r1-T12 Phase 3 tree passed in 37 s: 70 changed tests and ruff on the changed files, with both plan test commands named as left for the close. `full_check.py --targeted` then reused that run and exited 0 in 1 s."]
unmeasured: "No run shows a model following the reworded coder and code steps; the scripts they call were run."
queue: "939"
---

## Change

`coder_gate.py set --phase` derives its commands from the diff at hand-back, as the phase check does. Both run lint on the changed files and the test files the phase changed or added. A changed Rust file runs its crate's unit tests, and a changed Go file its package's tests. No plan test command runs in a phase: each is named as left for the close. A phase in which no test ran says so and names the changed code files. A listed lint command that names folders runs on the changed files inside them; one that cannot be narrowed safely runs as written and is named. Type checks and clippy are unchanged. The gate denies when the phase's base commit cannot be resolved.

Rule files: `claude/.claude/skills/code/SKILL.md`, `claude/.claude/skills/code/phase-end-block.md`, `claude/.claude/skills/coder-core/SKILL.md`.

## Evidence

r1-T12 Phase 3 ran the same 1,194 tests five times, four on unchanged code. The gate and the phase check both took the plan's folder command as targeted because it had a label.

## Result

On a copy of the r1-T12 Phase 3 tree the phase check exits 0 in 37 to 65 seconds and runs 70 tests. The plan's wide test command alone took 438 seconds there.

## Watch

-

## Back-out

-
