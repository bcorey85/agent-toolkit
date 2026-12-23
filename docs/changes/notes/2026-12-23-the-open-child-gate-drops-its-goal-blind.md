---
type: "Change"
change_type: "removed"
title: "The open-child gate drops its goal-blind-researcher half"
description: "Removes the goal-blind-researcher half of the open-child hand-back gate and its spec-budget entry; no agent of that name exists."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-23T14:58:09-06:00"}
seq: 7
origin: "user"
kind: "fix"
components: ["script/open-child-gate", "script/spec-budget-gate"]
evidence: ["census"]
watches: []
test: ""
queue: "1016"
---

## Change

- `review/open_child_gate.py` gates only `code-fork`. The goal-blind-researcher block reason, its once-per-agent block and the gated-agent table are gone.
- `gates/spec_budget_gate.py` no longer lists `goal-blind-researcher.md` among the guarded agent files.
- `tests/scripts/test_open_child_gate.py` runs the shared-behavior cases as `code-fork`.

## Evidence

census: `agents/goal-blind-researcher.md` was deleted when `goal_blind_research.py` replaced it, so no hand-back can carry that agent type.

## Result

The code-fork gate behaves as before, fail-open on an unreadable transcript included.

## Watch

-

## Back-out

Restore the removed branch of `review/open_child_gate.py`, the `AGENT_FILES` entry and their tests.
