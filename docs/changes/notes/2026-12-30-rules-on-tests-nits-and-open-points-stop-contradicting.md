---
type: "Change"
change_type: "changed"
title: "Four rules on tests, nits and open points stop contradicting each other"
description: "In /peer-review only a test that pins a bug counts, whoever finds it. The test-reviewer keeps to the nit limit that the label check already enforces. In the close the two list reviewers get no open points."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-30T17:30:00-06:00"}
seq: 7
origin: "session-report"
kind: "fix"
components: ["skill/close-branch", "skill/peer-review", "agent/test-reviewer"]
evidence: ["home evidence", "work log", "code read"]
watches: []
asked: "2026-12-30: the lead session of agent-evals asked for the wording. The user ruled at 12:22 that /peer-review reports nothing on test code but a test that pins a bug, whoever found it, and that this holds for copies in test code too. Passed on by the lead session of agent-evals"
searched: {"by": "a session that did not write the change, with rg over the rule texts for open points, tests in /peer-review, scope: bug-pinning and nits", "others": []}
unmeasured: "No session has run on the new texts and the rule meter did not run."
---

## Change

- `claude/.claude/skills/close-branch/SKILL.md`: the copy-reviewer and the domain-language-reviewer no longer get the open points.
- `claude/.claude/skills/peer-review/comment-bar.md`: on tests only a test that pins a bug counts, whoever found it. The mention of smell:S2, a rule on test code alone, goes with it.
- `claude/.claude/skills/peer-review/SKILL.md`: the list of what the test-reviewer leaves out is gone. Its own file now says it.
- `claude/.claude/skills/_shared/reviewer/packs/test.md`: `scope: bug-pinning` runs Intent steps 1 and 2 and reports only `PINS-BUG`. The own nit rule is gone.
- `claude/.claude/skills/_shared/reviewer/core.md` and `claude/.claude/skills/_shared/review-loop.md`: the exception for a pack with its own nit rule is gone. No pack has one now.
- `claude/.claude/scripts/lib/review_row_vocab.py` stays: it already enforces the limit of two nits that the core states.
- `claude/.claude/agents/bug-reviewer.md`, `claude/.claude/agents/docs-reviewer.md`, `claude/.claude/agents/smell-reviewer.md` and `claude/.claude/agents/test-reviewer.md` are built from these.

## Evidence

- **Tests in /peer-review.** In the real run of 30 December the test-reviewer left the planted weak test alone, and the smell-reviewer's finding on it still reached the report to the user.
- **Nits.** The label check refused the test-reviewer's nits in 3 recorded closes. At work, 59 nits of the test-reviewer since 1 December are all logged with no action.
- **Open points.** Of two recorded closes one gave them to the two list reviewers and one did not. The review loop says that they get nothing else.

## Result

Not measured.

## Watch

Nothing.

## Back-out

Revert the commit.
