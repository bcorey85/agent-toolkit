---
type: "Change"
change_type: "fixed"
title: "Preserve verbatim run notes across /code resume phases and set aside stale run notes"
description: "Invalidate stale start records and older run notes on /code resume after an unstarted fresh launch or plan switch, preserve launch and plan metadata across ticked phases, and include run-notes.txt in the Step 3 coder prompt template."
generated: {"by": "antigravity/gemini-4-neon", "at": "2026-12-15T23:39:05-06:00"}
seq: 8
origin: "work-count"
asked: "2026-12-16: the user told the orchestrating session to merge every non-bench queue item, these fixes included, for the morning toolkit release."
kind: "fix"
components: ["script/phase-start", "skill/code"]
evidence: ["tests"]
watches: []
test: "tests/scripts/test_phase_start_notes.py::PhaseStartNotesTest.test_resume_after_an_unstarted_fresh_launch_sets_older_run_notes_aside"
queue: "63"
---

## Change

- Added `newest_fresh_launch(session_id, repo)` in `claude/.claude/scripts/lib/code_launch_notes.py` to locate the newest non-resume `/code` launch for the repo in the calling session's transcript (fail-open).
- Updated `claude/.claude/scripts/code/phase_start.py` to record optional `"plan"` and `"launch"` (`{"session_id", "end"}`) in `start.json`, detect a stale kept record on `--resume` (different plan, or a newer/other-session/unstamped fresh `/code` launch), skip `repeat_stop_unchanged` when stale, set aside the older start record and `run-notes.txt` with a fresh `run_id`, and preserve `"launch"` and `"plan"` when carrying `run_id` across a ticked phase.
- Updated `claude/.claude/skills/code/SKILL.md` Step 3 coder prompt template to include `<run folder>/run-notes.txt` verbatim when present and non-empty.

## Evidence

Before the change, all three new CLI tests in `tests/scripts/test_phase_start_notes.py` failed (`test_resume_after_an_unstarted_fresh_launch_sets_older_run_notes_aside`, `test_resume_across_two_phases_keeps_run_notes_for_coder_packet`, and `test_resume_for_another_plan_sets_older_plan_notes_aside`). After the change, all pass and `coder_packet.py` carries multi-phase notes verbatim.

## Result

Resumed `/code` runs keep verbatim run notes across phases of the same plan without leaking notes from an earlier run after a fresh launch stops before `--new-run` or when resuming a different plan.

## Watch

-

## Back-out

Revert the edits to `code_launch_notes.py`, `phase_start.py`, `skills/code/SKILL.md`, and `tests/scripts/test_phase_start_notes.py`.
