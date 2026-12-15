---
type: "Change"
change_type: "changed"
title: "Drop adr_flow status, add no-ADR plan cleanup, and prompt for PR and ADR after close-branch recap"
description: "Remove adr_flow.py status, add adr_flow.py finish --no-adr for safe plan-folder deletion when no ADR is written, and have /close-branch prompt after the recap to commit, push, open the PR, run /adr, and delete the plan folder."
generated: {"by": "antigravity/gemini-4-neon", "at": "2026-12-14T21:47:34-06:00"}
seq: 4
origin: "user"
kind: "user-rule"
components: ["script/adr-flow", "skill/adr", "skill/close-branch"]
evidence: ["user ruling 2026-12-14", "tests/scripts/test_adr_flow.py"]
watches: []
asked: "2026-12-14: stop fighting over deleting the plan folder by dropping adr_flow status, having /close-branch prompt after the recap to commit, open a PR when none exists, and run /adr to delete the plan folder even when no ADR is written"
unmeasured: "User-ruled workflow change to /close-branch and /adr; script behavior covered by test_adr_flow.py."
queue: "677"
---

## Change

- Deleted `adr_flow.py status` and its helpers (~150 LOC) in `claude/.claude/skills/adr/scripts/adr_flow.py` and its status-only tests in `tests/scripts/test_adr_flow.py`.
- Added `adr_flow.py finish --no-adr --task-dir <absolute-task-dir>`, reusing `validate_task_dir` so no-decision branches and repos without `docs/decisions/` safely delete `docs/plans/<slug>/` without drafting an ADR.
- Updated `claude/.claude/skills/adr/SKILL.md` so the decision gate deletes the plan folder via `--no-adr` when no ADR is needed.
- Updated `claude/.claude/skills/close-branch/SKILL.md`, `claude/.claude/skills/_shared/closing-phases.md`, and `README.md` to drop `adr_flow.py status` and prompt after the Step 6 recap to commit, push, open the PR (if none exists), run `/adr`, and delete the plan folder.

## Evidence

User ruling 2026-12-14 on #677; `tests/scripts/test_adr_flow.py` (117 tests, 0 failed) and `bash tests/lint.sh` pass.

## Result

No-decision branches and `agent-evals` lanes no longer stall on `adr_flow.py status`, and `/close-branch` guides the commit, PR, `/adr`, and plan-folder deletion in one post-recap step once the user has read the diff.

## Watch

-

## Back-out

Revert the branch commit in `agent-toolkit`.
