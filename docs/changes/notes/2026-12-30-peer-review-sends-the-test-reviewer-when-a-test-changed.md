---
type: "Change"
change_type: "changed"
title: "/peer-review sends the test-reviewer when a pull request changes tests"
description: "A pull request that changes a test file now also gets the test-reviewer: first tests that hold a wrong value in place, then weak assertions, then tests to delete. It asks for a missing test only for the happy path of a ticket AC."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-30T10:40:00-06:00"}
seq: 6
origin: "session-report"
kind: "user-rule"
components: ["skill/peer-review", "agent/test-reviewer"]
evidence: ["code read"]
watches: []
asked: "2026-12-30T10:27-06:00: the user ruled that the test-reviewer goes into /peer-review for the next release, passed on by the lead session of agent-evals"
unmeasured: "The new lines are not yet run on a real pull request, and the rule meter did not run."
searched: {"by": "a session that did not write the four lines, with rg over the rule texts for the reviewers of /peer-review, changed tests, missing tests and scope: cull", "others": ["skills/_shared/review-loop.md stays: it owns the check for changed tests and the prompt that the new lines point to", "skills/_shared/rules/required-tests.md stays: the same bar for a missing test, and the reviewer already reads it", "skills/peer-review/comment-bar.md stays: it decides afterwards which findings become a comment", "skills/_shared/reviewer/packs/test.md joined: its description did not name /peer-review as a caller"]}
---

## Change

- `claude/.claude/skills/peer-review/SKILL.md`: step 4 finds the changed tests of the pull request, and sends `test-reviewer` for the parts that have one, in the same message as the other reviewers.
- `claude/.claude/skills/_shared/reviewer/packs/test.md` and `claude/.claude/agents/test-reviewer.md`: the description names `/peer-review` as a caller.
- `tests/test_quality.py`: `MAX_RULE_TEXT_WORDS` is the count with these lines.

## Evidence

The user's ruling. A helper ran the check for changed tests against two bases: it lists the test files of a branch that changed some, and nothing for one that changed none.

## Result

Not yet run on a real pull request.

## Watch

Nothing.

## Back-out

Revert the commit.
