---
type: "Change"
change_type: "changed"
title: "Collapse fork_children.py and check_discovery.py"
description: "Collapse accumulated patches in code/fork_children.py (#835) and code/check_discovery.py (#837) into unified abstractions while keeping all external contracts intact."
generated: {"by": "antigravity/gemini", "at": "2026-12-19T21:22:58-06:00"}
seq: 7
origin: "user"
kind: "fix"
components: ["script/fork-children", "script/check-discovery"]
evidence: ["churn-collapse"]
watches: []
test: ""
queue: ["835", "837"]
---

## Change

- **#835 (`claude/.claude/scripts/code/fork_children.py`, 301 -> 287 lines):** Unified launch-result and meta-parent child candidates in `child_ids` into a single set filtered by `is_live_agent` (removing the special-case `live_launched` vs `live_named` split), folded `stop_fork_loop` result mapping into `STOP_RESULTS`, and simplified `scan_fork_commands`, `started_inside_fork_run`, `loop_not_linked_reason`, and `fork_repo`.
- **#837 (`claude/.claude/scripts/code/check_discovery.py`, 298 -> 255 lines):** Replaced the multi-pass path filtering and duplicate `nested_package_folders` / `parts_to_run` walks with a single-pass `ChangeScope` classifier (`classify_changed_paths` + `_classify_path`), folded `makefile_target_command` / `package_check_command` / `own_test_command` into `repo_target_command`, collapsed `package_part_commands` / `nested_package_part_commands` into `resolved_package_commands`, and removed dead `wrapper_shell` / `manage_py_words` aliases in favor of importing `django_manage` directly.

## Evidence

Issues #835 (6 fix commits in 90 days on `fork_children.py`) and #837 (5 fix commits in 90 days on `check_discovery.py`).

## Result

Both modules are shorter and fold accumulated patch branches into single abstractions with all 182 existing tests and `tests/lint.sh` passing.

## Watch

-

## Back-out

Revert the collapse commit on `claude/.claude/scripts/code/fork_children.py` and `claude/.claude/scripts/code/check_discovery.py`.
