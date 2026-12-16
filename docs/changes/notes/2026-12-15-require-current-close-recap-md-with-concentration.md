---
type: "Change"
change_type: "fixed"
title: "Require current close-recap.md with concentration lines and concrete smoke-test checklist before close-pass tick"
description: "Refuse to tick a /close-branch phase until a current close-recap.md carries the concentration gate line, diff split line, and concrete smoke-test checklist steps."
generated: {"by": "antigravity/gemini-4-neon", "at": "2026-12-15T23:38:34-06:00"}
seq: 7
origin: "work-count"
asked: "2026-12-16: the user told the orchestrating session to merge every non-bench queue item, these fixes included, for the morning toolkit release."
kind: "fix"
components: ["script/plan-edit", "script/phase-start", "skill/close-branch"]
evidence: ["tests"]
watches: []
test: "tests/scripts/test_plan_edit.py::PlanEditAndRelayCountsTests.test_tick_of_close_pass_refuses_missing_or_incomplete_recap"
queue: "43"
---

## Change

- Added `CLOSE_RECAP_FILE` (`close-recap.md`) and `PREVIOUS_CLOSE_RECAP_FILE` (`close-recap.prev.md`) in `claude/.claude/scripts/lib/code_run_names.py`.
- Updated `claude/.claude/scripts/code/phase_start.py` (`prepare_run_folder`) to move any prior `close-recap.md` aside via `script_utils.move_aside`.
- Updated `claude/.claude/scripts/code/plan_edit.py` (only on the `/close-branch` tick branch) to require a current `<run folder>/close-recap.md` (mtime >= `phase.json`) containing `### Concentration` with both `Concentration gate:` (counts + `Not triggered`/`TRIGGERED` verdict) and `Diff split:` (counts + `No part over`/`OVERSIZED:` verdict) lines and a `### Smoke-test checklist` section with concrete, non-placeholder steps.
- Updated `claude/.claude/skills/close-branch/SKILL.md` Step 6 to write `<run folder>/close-recap.md` with verbatim concentration lines and concrete smoke-test steps before printing it.

## Evidence

Before the change, `test_tick_of_close_pass_refuses_missing_or_incomplete_recap` failed (`AssertionError: 0 != 2` when ticking a close pass with no `close-recap.md`). After the change, missing, stale, incomplete concentration, and empty/placeholder smoke-test recaps exit 2 while a complete recap ticks cleanly.

## Result

A `/close-branch` phase cannot tick while its recap is missing, stale, omits the concentration or diff-split verdict, or leaves the smoke-test checklist empty or filled with placeholders.

## Watch

-

## Back-out

Revert the edits to `code_run_names.py`, `phase_start.py`, `plan_edit.py`, `skills/close-branch/SKILL.md`, and `tests/scripts/test_plan_edit.py`.
