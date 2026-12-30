---
type: "Change"
change_type: "fixed"
title: "/pr-comments reads the pull request you name"
description: "/pr-comments with a pull request's number read the current branch's pull request all the same. Now it reads the named one, and works in the checkout on that branch."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-30T12:50:00-06:00"}
seq: 8
origin: "session-report"
kind: "fix"
components: ["skill/pr-comments"]
evidence: ["code read"]
watches: []
searched: {"by": "a helper on Pi that did not write the text, with a search over the rule texts, the script guidance and the settings", "others": ["skills/peer-review/SKILL.md stays: it uses the same script and works in a temporary checkout of its own, read only", "orchestration.md stays: it says when to make a worktree, not which existing one to use", "skills/review-findings/SKILL.md stays: it keeps findings already handed over, not an earlier table of the conversation"]}
unmeasured: "The script ran on real pull requests. The skill itself has not run on the new text."
---

## Change

- `claude/.claude/skills/pr-comments/SKILL.md`: step 1 passes the number the user named, and every later step runs in the checkout on that pull request's branch. When no checkout is on it, the skill says so and stops. Two sentences on what the script's output holds went, since the script's own header says it.
- `claude/.claude/skills/pr-comments/fetch-pr-comments`: the output also names the pull request's branch and its checkout. The message for a missing pull request no longer runs the number into the text.

## Evidence

Reported from the work machine on 2026-12-29 (agent-evals #1142): the skill gave the script no argument, though the script takes a number.

## Result

A review by a fresh bug-reviewer found three faults, all fixed: a fork's pull request matched a local branch of the same name, a branch with another local name was no longer found, and an earlier triage of another pull request was reused. Run by hand on this repo: a named pull request with a checkout gives that checkout, one without a checkout gives an empty one, no argument gives the current checkout, and a number that does not exist ends with exit 1.

## Watch

Nothing.

## Back-out

Revert the commit.
