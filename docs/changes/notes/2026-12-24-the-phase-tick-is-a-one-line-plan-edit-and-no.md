---
type: "Change"
change_type: "removed"
title: "The phase tick is a one-line plan edit and no script gates it"
description: "/code ticks a phase with a plain edit, and plan_edit.py tick no longer asks for a check, a credit, a recap or closed boxes."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-24T16:43:43-06:00"}
seq: 9
origin: "user"
kind: "user-rule"
components: ["skill/code"]
evidence: ["user rule", "work log"]
watches: []
asked: "2026-12-24: cut this step from the build so one phase costs close to plain Claude"
unmeasured: "No round has run on the leaner build yet; the user ruled the cut."
---

## Change

- `skills/code/SKILL.md`: the tick is an edit of the Phase Status line.
- `scripts/code/plan_edit.py`: `tick` only marks the box. `review-base` takes the base from HEAD's one parent, not from the run's saved binding.
- `lib/full_check_receipt.py`: `current_phase_evidence` had no other reader and is gone, with its tests.

## Evidence

Two real runs: the build took 76 and 95 model requests against 29 and 22 for plain Claude with the same plan, and toolkit steps touched about half of them.

## Result

Not measured yet.

## Watch

-

## Back-out

Revert the commit.
