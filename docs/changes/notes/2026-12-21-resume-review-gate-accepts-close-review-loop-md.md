---
type: "Change"
change_type: "fixed"
title: "Resume review gate accepts close-review-loop.md"
description: "Accept close-review-loop.md in resume_review_gate, rename record_phase_result to require_phase_evidence, and drop stale phase-credit wording from code/SKILL.md."
generated: {"by": "antigravity/gemini-neon", "at": "2026-12-21T21:58:10-06:00"}
seq: 9
origin: "session-report"
kind: "fix"
components: ["skill/code", "script/phase-start"]
evidence: ["issue #921"]
watches: []
test: "tests/scripts/test_fork_write_scope.py::ResumeReviewTest.test_a_close_branch_review_state_file_allows_the_stop"
asked: "2026-12-21: User approved accepting close-review-loop.md as review evidence for a stop and landing despite the 2026-12-14 HOLD on run notes, which this change does not touch."
queue: "921"
---

## Change

Added `close-review-loop.md` to `resume_review_gate.REVIEW_STATE_FILES`, renamed `review_driver.record_phase_result` to `require_phase_evidence`, and removed the stale "and do not record phase credit" phrase from `claude/.claude/skills/code/SKILL.md`.

## Evidence

Issue #921: `/close-branch` Step 4 writes `close-review-loop.md`, which `resume_review_gate.py` ignored, blocking `stop.md` writes on Close pass resumes that changed source.

## Result

Close pass resumes that ran `/close-branch` Step 4 can write `stop.md`, and the phase-evidence gate name and skill text match current behavior.

## Watch

-

## Back-out

-
