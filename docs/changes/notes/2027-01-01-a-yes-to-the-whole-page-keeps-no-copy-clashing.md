---
type: "Change"
change_type: "changed"
title: "A yes to the whole page keeps no copy, clashing name or unused code"
description: "A yes to the whole breakdown page no longer keeps a copy, a clashing name or unused code."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2027-01-01T18:16:30-06:00"}
seq: 4
origin: "user"
kind: "user-rule"
components: ["skill/close-branch", "agent/smell-reviewer", "agent/phase-look-reviewer", "skill/eng-spec", "skill/code"]
evidence: ["user rule", "replay"]
watches: []
asked: "2027-01-01T18:09-06:00: does not like that unused code stayed because it was on the page; approved the exact wording the same day"
proof: ["replay of one finished ticket's close, 2027-01-01, with the new texts: the structure reviewer filed all three unused pieces it had left because of the page, and a fresh session that gave each item on the copies and names lists its end kept none of the 85 because of the page"]
searched: {"by": "a fresh agent read the rule texts, agents, skills, scripts, README and docs for what a yes to a plan or a page settles", "others": ["claude/.claude/skills/_shared/review-loop.md joined: reviewers are told of the page the user approved, no more of a ruling on homes and names", "claude/.claude/skills/eng-spec/SKILL.md joined: the page binds the plan", "claude/.claude/agents/plan-verifier.md joined: a home is checked as signed off, no more as named", "claude/.claude/skills/architect-core/SKILL.md stays: the plan is still written by the page", "claude/.claude/skills/_shared/rules/who-rules.md stays: it covers single lines put to the user as decided for them"]}
queue: "1158"
---

## Change

`claude/.claude/skills/_shared/rules/plan-is-a-guide.md` is the one home; the script fills it into `claude/.claude/skills/_shared/reviewer/core.md`, `claude/.claude/agents/bug-reviewer.md`, `claude/.claude/agents/docs-reviewer.md`, `claude/.claude/agents/smell-reviewer.md`, `claude/.claude/agents/test-reviewer.md`, `claude/.claude/skills/coder-core/SKILL.md` and `claude/.claude/agents/plan-verifier.md`. What had said otherwise follows it: `claude/.claude/skills/close-branch/SKILL.md`, `claude/.claude/agents/phase-look-reviewer.md`, `claude/.claude/skills/code/page-look.md`, `claude/.claude/skills/code/SKILL.md`, `claude/.claude/skills/eng-spec/SKILL.md`, `claude/.claude/skills/eng-spec/phases/5a-breakdown.md`, `claude/.claude/skills/eng-spec/phases/6b-review.md`, `claude/.claude/skills/_shared/review-loop.md`, `claude/.claude/skills/_shared/page-head.md`, `claude/.claude/skills/adr/SKILL.md`.

## Evidence

On the first ticket built from a page, the close's reviewers had named 14 of the 25 copies, names and pieces of extra weight that stayed. Six of the 14 stayed because the user had approved the whole page.

## Result

In the replay those six all end as fix. 76 of the 85 items do, against about 36 in the real close. How much of that comes from the rule and how much from a session that had not written the code is not known, and no fix was made or tried in the replay. At least one of the 76 would fail: the real close had tried that merge, a test that guards imports went red, and it was put back. Of the reviewers only smell-reviewer was run again; bug, docs and test reviewers got the same sentence without a run.

## Watch

The size and price of the next close, and a merge that changes what a user sees or joins two rules with different reasons.

## Back-out

Revert the two commits.
