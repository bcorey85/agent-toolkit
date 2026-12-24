---
type: "Change"
change_type: "removed"
title: "/code reads its phase from the plan and starts with no start or scope script"
description: "phase_start.py and phase_scope.py are gone; /code reads the plan's phase, saves the run notes itself and starts."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-24T16:47:12-06:00"}
seq: 11
origin: "user"
kind: "user-rule"
components: ["skill/code", "shared/lane-brief"]
evidence: ["user rule", "work log"]
watches: []
asked: "2026-12-24: cut this step from the build so one phase costs close to plain Claude"
unmeasured: "No round has run on the leaner build yet; the user ruled the cut."
---

## Change

- Gone: `phase_start.py`, `phase_scope.py`, `run_notes_owner.py`, `code_launch_notes.py` and the helpers only they used.
- `skills/code/SKILL.md`: the builder writes the run notes, reads `git diff HEAD`, and runs no scope check.
- `phase_change_file.py` no longer leaves out files that were dirty before the run.
- `phase_rulings.py`: one run id, the review run's; `record` makes one when there is none. A later close or review renews it, so it no longer confirms rulings recorded during the build.
- No script now refuses a next phase the user has not answered, lists files no phase names, or checks at start that a lane's orchestrating session is live.

## Evidence

Two real runs: toolkit steps touched about half of the build's model requests, and phase start was one that did nothing else.

## Result

Not measured yet.

## Watch

-

## Back-out

Revert the commit.
