---
type: "Change"
change_type: "changed"
title: "A plan is no reason to leave a finding out"
description: "In the close and in /refactor only the ticket and the user's own rulings settle a finding. The plan and the planner's choices no longer keep one out."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-28T20:30:29-06:00"}
seq: 34
origin: "user"
kind: "user-rule"
components: ["skill/close-branch", "skill/refactor", "agent/smell-reviewer"]
evidence: ["user rule", "transcript read"]
watches: []
asked: "2026-12-28: the user treats a plan as a loose guide, and only the ticket and their own decisions bind the builder and the reviewers"
unmeasured: "Whether reviewers now ask again what the user has already answered is not counted yet."
queue: "1104"
---

## Change

- `skills/close-branch/SKILL.md`, Step 3: a finding is rejected only when the code shows it wrong. The plan, a planner's choice and the cost are no reasons. The last message no longer counts structure points that a plan keeps.
- `skills/refactor/scripts/refactor_flow.py`, `branch-prep`: the block that listed the files a plan names, and turned each finding that would reshape one into a question, is gone. The reviewer's own text holds the rule on what binds. The `[plan-structure]` tag is gone from `skills/refactor/SKILL.md` and `skills/_shared/refactor-rows.md`, and `required_structure` from `scripts/lib/plan_sections.py`.
- Six tests in `tests/scripts/test_refactor_flow.py` went with that block, their only subject. Ruled by the orchestrating session on 2026-12-28.
- The structure reviewer judges an unasked file by the ticket and the user's rulings, not by the plan's phases.

## Evidence

In one whole close on a practice build, the session rejected three structure findings and named a decision that the planner had made as the reason each time.

## Result

Not run with this text yet.

## Watch

-

## Back-out

Revert the commit.
