---
type: "Change"
change_type: "fixed"
title: "A user's approval counts only for the task it was given for"
description: "A recorded ruling is tied to its plan, ticket or named task. The next task in the same checkout no longer sees it, and the close of the same task still does."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T22:15:00-06:00"}
seq: 35
origin: "session-report"
kind: "fix"
components: ["script/phase-rulings", "skill/code", "skill/close-branch", "shared/review-loop"]
evidence: ["dry run of the old and the new flow"]
watches: []
test: "tests/scripts/test_phase_rulings.py::PhaseRulingsTests.test_a_ruling_of_one_task_does_not_count_for_the_next"
---

## Change

- `scripts/code/phase_rulings.py`: `record`, `list` and `verify` need `--task`: the plan file, else the ticket id, else the name on the `Task:` line of the run notes. A plan path may be relative, absolute or its folder. Rows of another task, and older rows with no task, are never shown.
- `scripts/code/write_stop.py`, `scripts/lib/close_state.py`: no run id is renewed any more. It is gone.
- `skills/code/SKILL.md`: the first line of the run notes names the task.
- `skills/close-branch/SKILL.md`, `skills/_shared/review-loop.md`: list rulings with the task.

## Evidence

Rulings were tied to an id that only a review or a close renewed. In a scratch repo an approval from one task was listed as valid in the next task of the same checkout, and an approval from a build was not listed in its own close.

## Result

Both cases pass as tests. A build that recorded rulings before this change must have them confirmed again.

## Watch

-

## Back-out

Revert the commit.
