---
type: "Change"
change_type: "changed"
title: "The structure reviewer names repeated test setup as a copy"
description: "A helper, factory or setup step that a diff writes again in test code is a copy for the structure reviewer, whatever its size. The test reviewer no longer claims copies in test code."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-28T16:38:41-06:00"}
seq: 29
origin: "user"
kind: "user-rule"
components: ["agent/smell-reviewer", "agent/test-reviewer"]
evidence: ["bench run", "user rule"]
watches: []
asked: "2026-12-28T16:36-06:00: the user said yes to adding the line about repeated test setup to the structure reviewer, taking the contradicting words out of the test rules, and landing both on master; earlier that day they ruled that a cleanup block repeated from other test files is a defect to send back in review"
unmeasured: "The bench ran on the text of v2.11.0, not on this one. The cut in the test reviewer's pack was not in it. The bench missed one of its own limits: a known find in app code was lost in 2 of 2 reviews."
queue: "1081"
---

## Change

- `claude/.claude/skills/_shared/reviewer/packs/smell.md`: one new line after smell:S2. In test code, smell:S1 also covers a helper, factory or setup step that the diff writes again, whatever its size. The repair is one helper with what differs passed in.
- The same pack no longer forbids an extraction in test setup, and no longer lists parallel test-setup blocks as a likeness to leave alone.
- `claude/.claude/skills/_shared/reviewer/packs/test.md`: the words that kept duplication inside test code with the test reviewer are gone. That pack had no rule for it, and the close does not send that reviewer.

Built again from these: `claude/.claude/agents/smell-reviewer.md`, `claude/.claude/agents/test-reviewer.md`.

## Evidence

The user's ruling: a new test file that repeats a cleanup block other test files have goes back in review.

A reader counted copies on two finished branches of the user's own tickets: app code 1, test code 10 groups, 3 of them a rewrite of an existing helper.

## Result

Bench of 2026-12-28, both arms the reviewer of v2.11.0, on with this line and off without it (agent-evals finding `2026-12-28-a-plain-copy-rule-for-test-code-alone-names-the`):

- Copies in tests that the user had forced by hand: on 7/8, off 0/8.
- Four fresh changes, two reviews each: on 28 joins asked for in test code, none judged wrong by both judges; off none asked for. Wrong joins over all code: 3 against 3.
- **The cost:** one known find in app code, named in 2 of 2 reviews off, 0 of 2 on. That missed the bench's last limit, and its recommendation was to hold. The user's ruling ships it.
- A review costs 1.38 dollars on, 1.32 off.

## Watch

Nothing by script. The count of copies in the user's next finished branches (agent-evals #1081) shows whether the groups in tests fall and whether app code stays near none.

## Back-out

Revert the commit.
