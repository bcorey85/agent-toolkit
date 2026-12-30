---
type: "Change"
change_type: "changed"
title: "Each item of the quality list goes to the one reviewer whose duty it is, and three rules on tests and nits stop contradicting each other"
description: "In the close the smell-reviewer keeps four of its ten items of the quality list. The bug-reviewer gets five and the test-reviewer one. In /peer-review only a test that pins a bug counts, whoever finds it. The test-reviewer keeps to the nit limit that the label check already enforces."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-30T17:30:00-06:00"}
seq: 7
origin: "session-report"
kind: "fix"
components: ["skill/close-branch", "skill/peer-review", "agent/smell-reviewer", "agent/test-reviewer"]
evidence: ["home evidence", "work log", "code read"]
watches: []
asked: "2026-12-30: the lead session of agent-evals asked for the wording. It passed on that the user wants only tests that pin a bug from /peer-review. Whether copies in test code go too is for the user to say"
searched: {"by": "a session that did not write the change, with rg over the rule texts for quality-read.md, open points, tests in /peer-review, scope: bug-pinning and nits", "others": ["skills/coder-core/quality-read.md stays: the close still holds the branch and its fixes against every item", "scripts/lib/review_row_vocab.py stays: it enforces the limit of two nits that the core states", "agents/coder.md stays: it owns the paths rule that item 2 points to"]}
unmeasured: "No session has run on the new texts and the rule meter did not run."
---

## Change

- `claude/.claude/skills/close-branch/SKILL.md`: the smell-reviewer judges items 1, 3, 4 and 11 of `quality-read.md`, 11 only for what is missing. Items 2, 6, 7, 8 and 9 (paths, repeated work, what the user sees, facts, callers) go to the bug-reviewer and item 10 (tests) to the test-reviewer. No item is dropped. The copy-reviewer and the domain-language-reviewer no longer get the open points.
- `claude/.claude/skills/peer-review/comment-bar.md`: on tests only a test that pins a bug counts, whoever found it. The mention of smell:S2, a rule on test code alone, goes with it.
- `claude/.claude/skills/peer-review/SKILL.md`: the list of what the test-reviewer leaves out is gone. Its own file now says it.
- `claude/.claude/skills/_shared/reviewer/packs/test.md`: `scope: bug-pinning` runs Intent steps 1 and 2 and reports only `PINS-BUG`. The own nit rule is gone.
- `claude/.claude/skills/_shared/reviewer/core.md` and `claude/.claude/skills/_shared/review-loop.md`: the exception for a pack with its own nit rule is gone. No pack has one now.
- `claude/.claude/agents/bug-reviewer.md`, `claude/.claude/agents/docs-reviewer.md`, `claude/.claude/agents/smell-reviewer.md` and `claude/.claude/agents/test-reviewer.md` are built from these.

## Evidence

- **The quality list.** It came with the close that has one review, on 24 December, and no note gives a reason for the smell-reviewer. In 11 of its reports from 7 recorded closes, two findings came from the list: a missing part of a user guide, which the docs-reviewer had named too, as a nit, and one query repeated for each item, which nobody else named. A session that did not write this change found the same two in the 9 reports it could read. It also found that no other reviewer asks all of items 2, 7, 8, 9 and 10, so they move and are not cut. In the work logs since 24 December, 20 findings of the smell-reviewer at a close: none is clearly from the list.
- **Tests in /peer-review.** In the real run of 30 December the test-reviewer left the planted weak test alone, and the smell-reviewer's finding on it still reached the report to the user.
- **Nits.** The label check refused the test-reviewer's nits in 3 recorded closes. At work, 59 nits of the test-reviewer since 1 December are all logged with no action.
- **Open points.** Of two recorded closes one gave them to the two list reviewers and one did not. The review loop says that they get nothing else.

## Result

Not measured.

## Watch

Nothing.

## Back-out

Revert the commit.
