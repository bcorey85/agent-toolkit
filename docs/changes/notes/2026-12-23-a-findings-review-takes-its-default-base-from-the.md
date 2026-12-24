---
type: "Change"
change_type: "fixed"
title: "A findings review takes its default base from the reviewed repo"
description: "A findings run takes its default base from the repo it reviews, not from its starting directory."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-23T22:44:59-06:00"}
seq: 19
origin: "session-report"
kind: "procedure-rule"
components: ["skill/review-findings"]
evidence: ["procedure run"]
watches: []
proof: ["2026-12-23: a Sonnet subagent started in worktree A followed step 1 with --repo naming worktree B, on another commit; every git command carried -C with B's path and the base was 1663d531, B's merge base, where A's is 4bd8c7ed"]
queue: "1049"
---

## Change

Step 1 of `claude/.claude/skills/review-findings/SKILL.md` reads the default branch and the merge base with `git -C <repo>`.

## Evidence

agent-evals#1049: read in the text, same class as agent-evals#1032. The old text was not reproduced.

## Result

One procedure run with the new text gave the reviewed repo's base. The old text was not run.

## Watch

-

## Back-out

Revert the commit.
