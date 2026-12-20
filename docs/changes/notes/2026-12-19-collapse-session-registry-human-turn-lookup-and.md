---
type: "Change"
change_type: "changed"
title: "Collapse session_registry, human_turn_lookup, and lane_status"
description: "Collapse session_registry.py, human_turn_lookup.py, and lane_status.py around LiveRegistry and LaneGitView (#836, #839)."
generated: {"by": "antigravity/gemini", "at": "2026-12-19T21:25:35-06:00"}
seq: 7
origin: "user"
kind: "fix"
components: ["script/session-registry", "script/human-turn-lookup", "script/lane-status"]
evidence: ["tests/scripts/test_session_registry.py", "tests/scripts/test_human_turn_lookup.py", "tests/scripts/test_lane_status.py", "tests/scripts/test_lane_status_git.py"]
watches: []
test: ""
queue: ["836", "839"]
---

## Change

Collapsed accumulated patches across `claude/.claude/scripts/lib/session_registry.py` (251 to 244 lines), `claude/.claude/scripts/lib/human_turn_lookup.py` (145 to 140 lines), and `claude/.claude/scripts/tools/lane_status.py` (530 to 491 lines) for #836 and #839.

- Added `LiveRegistry` in `lib/session_registry.py` as a single-scan snapshot of live session rows, with shared `non_empty_text` validation and flattened `wrote_inside` scanning, keeping all existing public entry points intact.
- Updated `lib/human_turn_lookup.py` to query `LiveRegistry.load()` once in `relaying_row` and share `non_empty_text` from `session_registry`.
- Introduced `LaneGitView` in `tools/lane_status.py` to hold per-run `--git` state (one `LiveRegistry` snapshot, one herdr agent list, lazy process table, and per-run default-branch cache), removing the standalone `ProcessRows` class and module-level `@functools.cache`.

## Evidence

`bash tests/lint.sh claude/.claude/scripts/lib/human_turn_lookup.py claude/.claude/scripts/lib/session_registry.py claude/.claude/scripts/tools/lane_status.py` passed with 0 errors. `python3 tests/parallel_tests.py tests/scripts/test_lane_status.py tests/scripts/test_lane_status_git.py tests/scripts/test_human_turn_lookup.py tests/scripts/test_session_registry.py tests/scripts/test_lanes.py tests/scripts/test_code_launch_gate.py tests/scripts/test_phase_start.py tests/scripts/test_code_wait.py` ran 262 tests in 8 files with 0 failures.

## Result

All three modules are smaller with negative net line growth, share one live-session snapshot model without redundant directory scans, and preserve all caller contracts and existing tests.

## Watch

-

## Back-out

Revert the commit on `collapse/session-lane-status-836-839`.
