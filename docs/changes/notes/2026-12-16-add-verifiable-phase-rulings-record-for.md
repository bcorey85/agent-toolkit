---
type: "Change"
change_type: "fixed"
title: "Add verifiable phase_rulings record for orchestrator-relayed user approvals"
description: "Added phase_rulings.py to record and verify orchestrator-relayed user rulings per /code run, rotated rulings on fresh runs in phase_start.py, and updated /code and review-loop prose to accept verified user rulings."
generated: {"by": "antigravity/gemini-4-neon", "at": "2026-12-16T22:53:52-06:00"}
seq: 3
origin: "session-report"
kind: "fix"
components: ["skill/code", "script/phase-start"]
evidence: ["tests"]
watches: []
test: "tests/scripts/test_phase_rulings.py::PhaseRulingsTests.test_record_list_and_verify_user_ruling_for_current_run"
asked: "2026-12-17: the user ruled that the #66 phase_rulings rotation in phase_start.py may ship despite the 2026-12-14 run-notes HOLD finding (2026-12-14-deterministic-run-notes-in-phase-start-py-and), because it does not touch run notes (relayed via tina #18755)."
queue: "66"
---

## Change

- Added `claude/.claude/scripts/code/phase_rulings.py` (`record`, `list`, `verify`) storing JSONL rulings in `<run folder>/rulings.jsonl` stamped with the current run's `run_id` from `start.json`, failing loudly (exit 2) on malformed rows and rejecting session-only or stale-run records when verifying `--by user`.
- Added `RULINGS_FILE` and `PREVIOUS_RULINGS_FILE` to `claude/.claude/scripts/lib/code_run_names.py`, rotated `rulings.jsonl` aside on any new `run_id` in `claude/.claude/scripts/code/phase_start.py`, and documented `code/phase_rulings.py` in `claude/.claude/scripts/CLAUDE.md`.
- Updated `claude/.claude/skills/code/SKILL.md` (**Resume**, **Tradeoff decisions**, **Plan impacts**) and `claude/.claude/skills/_shared/review-loop.md` (Step 6) so a `/code` fork accepts a relayed user approval when verified via `phase_rulings.py list <repo> --by user`, while still rejecting unrecorded proposals from other sessions.

## Evidence

`tests/scripts/test_phase_rulings.py` verifies recording and validating `--by user` rulings for the current run, rejecting `--by session` rulings on `--by user` verification, rotating prior rulings on `phase_start.py --new-run`, and failing loudly on malformed `rulings.jsonl`.

## Result

Orchestrating sessions can relay a user's explicit approval into a running `/code` fork through a verifiable per-run record without forcing the user to repeat approval, while unverified or stale claims remain rejected.

## Watch

-

## Back-out

Remove `claude/.claude/scripts/code/phase_rulings.py` and `tests/scripts/test_phase_rulings.py`, and revert edits to `code_run_names.py`, `phase_start.py`, `skills/code/SKILL.md`, and `skills/_shared/review-loop.md`.
