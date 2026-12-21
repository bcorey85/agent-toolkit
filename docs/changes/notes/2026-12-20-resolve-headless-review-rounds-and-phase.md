---
type: "Change"
change_type: "changed"
title: "Resolve headless review rounds and phase checkpoints once"
description: "Headless reviews use the saved roster on resume when present; otherwise they derive it from the saved diff, round number and scope. Split lens text comes from the saved diff. Reviews validate findings at entry and use one launch target. Phase handoff checkpoints returned stages and reads one registry snapshot for a refusal."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-20T10:13:49-06:00"}
seq: 7
origin: "user"
kind: "fix"
components: ["skill/review", "skill/code"]
evidence: ["review_core.py start, check-final and record --seeded", "tests/scripts/test_review_driver_resume.py", "tests/scripts/test_code_phase.py"]
watches: []
test: "tests/scripts/test_code_phase.py::CodePhaseTest.test_the_started_review_is_saved_before_the_wait"
asked: "2026-12-20: The user selected five behavior-preserving refactors for headless review and phase recovery."
queue: "856"
---

## Change

Build the ordered roster with its lenses. Derive prior findings from the preceding round. For a recorded driver round, run rows use the dispatched roster; non-seeded CLI records use the saved roster or derive it if absent. Validate each seed, CLI batch or reviewer reply once. Resolve the review target before launch and read final evidence separately. Let the phase dispatcher checkpoint each returned stage and use one live session snapshot to explain a stale report-to name.

## Evidence

The previous driver validated normalized replies again and read the same saved run separately for resume and check options. Phase steps both changed the saved stage and returned a flag. One refusal could mix registry scans.

## Result

The old and new CLI returned identical start and anonymous seeded-batch responses. The new CLI resumed the old checkpoint with the same next action. Existing checks cover reviewer retries, scoped checks, resume, telemetry, coder rewinds and the checkpoint before a detached review wait. Live reviewer routing and prompts are unchanged.

## Watch

-

## Back-out

Revert the review and phase changes together. Finish pending reviews with the version that wrote their checkpoints before rolling back.
