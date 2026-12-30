---
type: "Change"
change_type: "changed"
title: "Copies and names each get one reviewer that lists all it finds"
description: "One reviewer lists copies in app code, another every name and word, each in one open look without the reviewer core; each item gets an end by the session that reads the list."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-30T07:29:30-06:00"}
seq: 3
origin: "user"
kind: "user-rule"
components: ["agent/copy-reviewer", "agent/domain-language-reviewer", "agent/smell-reviewer", "agent/code-reviewer", "agent/test-reviewer", "agent/complexity-reviewer", "skill/close-branch", "skill/refactor", "skill/review", "skill/review-run", "skill/peer-review", "shared/review-loop", "shared/fork-runner", "shared/refactor-rows"]
evidence: ["user rule", "home evidence"]
watches: []
asked: "2026-12-30: the user ruled that names and words belong to the domain-language-reviewer alone and that copies get a reviewer of their own, passed on by the lead session of agent-evals #1102"
proof: ["agent-evals #1102, both reviewers on two finished changes, two looks each: 14.0 known problems found a pair of looks, 45.0 items, 4 of 180 items in tests or docs, 2.60 dollars a pair; one reviewer for both: 16.75, 43.0, 0 of 172, 1.52 dollars"]
unmeasured: "The glossary part of the domain-language-reviewer: neither practice change has a glossary. How a close handles the two lists. The audit prompt of /refactor. The new hand-off lines."
searched: {"by": "the session that wrote the change, with git grep for the reviewer names, naming, names and smell:S5", "others": ["agents/coder.md stays: the builder still writes by the names and copies rules", "skills/coder-core/quality-read.md stays: the builder reads its own names there", "skills/glossary/SKILL.md stays: the user runs it to set or unify terms", "opencode/.config/opencode/agents/smell-reviewer.md stays: the port is skipped on purpose"]}
queue: "1102"
---

## Change

- New `agents/copy-reviewer.md`: one look for what is in app code twice or more. No tests, docs, comments, migrations or generated files.
- `agents/domain-language-reviewer.md` is written by hand now, with no reviewer core and no pack. It looks for words that clash in app code on every branch, and holds added names and words against the repo's written naming rules, its glossary and the user's rulings. It runs on Opus, before on Sonnet.
- `smell-reviewer` keeps copies and the reuse search for test code, and written rules on layout, structure and comments. It judges no name.
- `/close-branch`, `/refactor`, `/peer-review` and round 1 of the review loop send both. Their lists carry no rule labels: the session gives each item its label, and `/close-branch` gives each item one of six ends.
- `/refactor` branch-prep prints no clone pairs, shapes or added functions any more, and the `HELPER TRIAL` line is gone. The scripts lose the code that only fed them. `refactor_flow.py helpers` stays.
- No reviewer looks for copies in docs. Round 2 of the review loop has no look for copies or names.

## Evidence

User rule: names and words have one reviewer.

## Result

The pair missed the line set before the run: 14.0 known problems a look on average, line 15. One reviewer with both questions found 16.75. Nearly the whole loss is on one of the two changes, where the pair found 7 and 7 and the one reviewer 13 and 12; copies and names both fell there. The split stays by the user's rule. The full test suite passes.

## Watch

Clashes of words and copies that reach the user after a close, and how many items of the two lists end `untrue` or `apart`.

## Back-out

Revert the commit.
