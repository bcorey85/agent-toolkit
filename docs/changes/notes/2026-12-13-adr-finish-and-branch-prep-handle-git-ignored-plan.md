---
type: "Change"
change_type: "fixed"
title: "adr finish and branch-prep handle git-ignored plan folders"
description: "adr_flow finish deletes git-ignored plan folders with plan.md and branch-prep resolves git-ignored branch plans."
generated: {"by": "antigravity/gemini-4-neon", "at": "2026-12-13T20:16:15-06:00"}
seq: 14
origin: "session-report"
kind: "fix"
components: ["skill/adr", "skill/refactor"]
evidence: ["incident"]
watches: []
test: "tests/scripts/test_adr_flow.py::AdrFlowTest.test_finish_deletes_git_ignored_plan_folder"
queue: "610"
---

## Change

`adr_flow.py` accepts `plan.md` as a plan file, uses `--ignored=matching`, and expands ignored ancestor directory entries when validating and checking mtimes. `refactor_flow.py` `branch-prep` resolves git-ignored branch plans via `resolve-task-dir.sh` before falling back to the unread-plan note.

## Evidence

incident

## Result

`/adr finish --task-dir` deletes git-ignored plan folders and `branch-prep` reads plan-required structure when the branch plan is resolvable.

## Watch

-

## Back-out

Revert the `adr_flow.py` and `refactor_flow.py` changes.
