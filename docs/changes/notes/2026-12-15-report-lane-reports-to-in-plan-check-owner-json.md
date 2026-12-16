---
type: "Change"
change_type: "changed"
title: "Report lane_reports_to in plan_check owner JSON for lane worktrees (script groundwork for #39)"
description: "Report lane_reports_to in plan_check.py owner JSON and append the lane escalation rule for plan- and session-owned criteria inside a herdr lane worktree (script groundwork only; #39 remains open for prose/replay)."
generated: {"by": "antigravity/gemini-4-neon", "at": "2026-12-15T23:39:53-06:00"}
seq: 10
origin: "work-count"
asked: "2026-12-16: the user told the orchestrating session to merge every non-bench queue item, these fixes included, for the morning toolkit release."
kind: "fix"
components: ["script/plan-format"]
evidence: ["tests"]
watches: []
test: "tests/scripts/test_plan_check.py::PlanCheckCliTest.test_owner_in_a_lane_worktree_names_lane_reports_to"
queue: "39"
---

## Change

This is the `plan_check.py owner` script groundwork half for #39 only; #39 remains open and unclaimed for the `skills/code/SKILL.md` prose and rule-meter/replay half (line 54 of `skills/code/SKILL.md` is untouched).

- Extracted criteria ownership and GitHub issue source helpers from `claude/.claude/scripts/lib/plan_criteria.py` into `claude/.claude/scripts/lib/plan_owner.py` (keeping `plan_format.py` re-exports intact and reducing `plan_criteria.py` below 800 lines), and added `lane_reports_to_for(folder)` using `lane_entries.entry_containing(folder)` (fail-open on `ImportError`/`LaneFileError`/`OSError`).
- Updated `folder_owner()` / `PlanFolder.owner()` to include `"lane_reports_to"` in the returned owner JSON and, when inside a lane reporting to a named session and `owner` is `plan` or `session`, append the escalation instruction to `"rule"`. Outside a lane, `"rule"` stays byte-identical to `CRITERIA_OWNER_RULES[owner]`.
- Updated the `plan_check.py` docstring to list `lane_reports_to`.

## Evidence

Before the change, `test_owner_in_a_lane_worktree_names_lane_reports_to` failed with `KeyError: 'lane_reports_to'`. After the change, `plan_check.py owner` returns `"lane_reports_to": "kiri"` with `"kiri"` in `"rule"` inside a lane worktree and `"lane_reports_to": null` with the unchanged rule outside a lane.

## Result

`plan_check.py owner` exposes whether a plan sits in a lane worktree and names its `reports_to` orchestrating session without changing behavior outside a lane.

## Watch

-

## Back-out

Revert the edits to `plan_owner.py`, `plan_criteria.py`, `plan_format.py`, `log_branch_row.py`, `plan_check.py`, `test_adr_flow.py`, `toolkit_paths.py`, and `tests/scripts/test_plan_check.py`.
