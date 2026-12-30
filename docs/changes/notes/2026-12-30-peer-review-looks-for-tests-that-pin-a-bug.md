---
type: "Change"
change_type: "changed"
title: "/peer-review looks for tests that pin a bug"
description: "A pull request that changes a test file now also gets the test-reviewer. It looks for one thing only: tests that pin a bug, whose expected value is the wrong one."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-30T10:40:00-06:00"}
seq: 6
origin: "session-report"
kind: "user-rule"
components: ["skill/peer-review", "agent/test-reviewer"]
evidence: ["user rule", "home evidence"]
proof: ["Real run of 2026-12-30 in ~/dev/evals/peer-review-run (turn/): /peer-review 244 on a copy of agent-toolkit #244 with one planted test that pins a bug and one planted weak test. test-reviewer started once, for the part with changed tests and not for the skill texts, reported the planted pin as its only finding, and left the weak test to another reviewer"]
watches: []
asked: "2026-12-30: at 10:27 the user ruled that the test-reviewer goes into /peer-review for the next release; later that day the user ruled that there it looks only for tests that pin a bug, nothing else. Both passed on by the lead session of agent-evals"
unmeasured: "One run on one pull request with a planted test. The rule meter did not run."
searched: {"by": "a session that did not write the four lines, with rg over the rule texts for the reviewers of /peer-review, changed tests and scope: bug-pinning", "others": ["skills/_shared/review-loop.md stays: it owns the check for changed tests that the new lines point to", "agents/test-reviewer.md stays: it owns what the bug-pinning scope does", "skills/peer-review/comment-bar.md stays: it decides afterwards which findings become a comment", "skills/_shared/reviewer/packs/test.md joined: its description did not name /peer-review as a caller"]}
---

## Change

- `claude/.claude/skills/peer-review/SKILL.md`: step 4 finds the changed tests of the pull request, and sends `test-reviewer` for the parts that have one, in the same message as the other reviewers. It gets `scope: bug-pinning`, which the agent already has, and reports only tests that pin a bug.
- `claude/.claude/skills/_shared/reviewer/packs/test.md` and `claude/.claude/agents/test-reviewer.md`: the description names `/peer-review` as a caller.
- `tests/test_quality.py`: `MAX_RULE_TEXT_WORDS` is the count with these lines.

## Evidence

The user's ruling, and one real run on a copy of a merged pull request, with nothing posted. A helper ran the check for changed tests against two bases: it lists the test files of a branch that changed some, and nothing for one that changed none.

## Result

The pull request had two parts. The test-reviewer started for the part with changed test files only, with `scope: bug-pinning`. Its one finding was the planted test that pins a bug, and it reached the report as part of the must-fix. It added a remark on the source line behind that same bug. It did not report the planted weak test: the smell-reviewer did. The run took 4.8 minutes and 7.15 dollars for all nine reviewers.

## Watch

Nothing.

## Back-out

Revert the commit.
