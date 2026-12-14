---
type: "Change"
change_type: "removed"
title: "Trim dead script_utils helpers and decouple live code scripts from code_wait"
description: "Delete eight zero-caller helpers from script_utils and script_core, and move /code run-folder path lookup out of code_wait into lib/code_run_folder.py so live phase_start and plan_edit no longer import code_wait."
generated: {"by": "antigravity/gemini-4-neon", "at": "2026-12-13T20:31:17-06:00"}
seq: 16
origin: "user"
kind: "fix"
components: ["script/script-utils", "skill/code"]
evidence: ["census"]
watches: []
test: ""
queue: "7"
---

## Change

Deleted seven zero-caller functions (`branch_or_placeholder`, `joined_distinct`, `ask_text`, `hanging_indent_lines`, `is_blocker`, `first_lines_holding`, `pop_option`) plus `NO_BRANCH` and dead `script_core.tracks_path` (and their dead unit test classes in `test_script_utils.py`). Moved `HANDOFF_FILE`, `PREVIOUS_HANDOFF_FILE`, `SCOPE_FILE`, and `PREVIOUS_SCOPE_FILE` into `lib/code_run_names.py` and `phase_dir` / `phase_dir_or_none` into `lib/code_run_folder.py`, removing `import code_wait` from live `code/phase_start.py` and `code/plan_edit.py` ahead of `#395` Phase 2 script deletion.

## Evidence

census

## Result

Net -107 LOC across `script_utils.py`, `script_core.py`, `test_script_utils.py`, and the live `/code` scripts, with zero behavior changes and `phase_start.py` / `plan_edit.py` decoupled from `code_wait.py`.

## Watch

-

## Back-out

Revert the commit.
