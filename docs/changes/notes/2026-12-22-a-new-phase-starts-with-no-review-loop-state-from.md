---
type: "Change"
change_type: "fixed"
title: "A new phase starts with no review-loop state from the last one"
description: "phase_start.py moves the review-loop state files aside unless a resume continues the same phase."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T23:17:13-06:00"}
seq: 16
origin: "session-report"
kind: "fix"
components: ["script/phase-start"]
evidence: ["reproduced on master 2026-12-22 with phase_start.py in a scratch repo", "a fork hit the failed Write on 2026-12-23 01:11 UTC"]
watches: []
test: "tests/scripts/test_phase_start.py::PhaseStartTest.test_review_loop_state_is_kept_only_by_a_resume_at_the_same_phase"
asked: "2026-12-22T23:50:54-06:00: the user asked for #995, the bug that keeps a finished phase from saving its stop, to be fixed, and approved this line"
queue: "995"
---

## Change

Any phase start other than a non-stale, same-phase resume renames review-loop.md and close-review-loop.md to their .prev.md names.

## Evidence

A resume that started another phase left the last phase's state file in place. The new fork's Write over it was refused with "File has not been read yet", and the earlier phase's text stayed. Reproduced on master on 2026-12-22 with phase_start.py in a scratch repo; a fork hit the failed Write on 2026-12-23 01:11 UTC.

## Result

A new phase writes a new state file. A non-stale, same-phase resume keeps the file and its pending asks.

## Watch

-

## Back-out

Revert the commit.
