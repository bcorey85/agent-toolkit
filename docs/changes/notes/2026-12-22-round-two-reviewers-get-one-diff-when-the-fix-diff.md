---
type: "Change"
change_type: "changed"
title: "Round-two reviewers get one diff when the fix diff is the base diff"
description: "When nothing differed from the base before the fix, the round-two prompt says so in one line and carries no second copy of the diff."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T20:34:56-06:00"}
seq: 12
origin: "hillclimb"
kind: "procedure-rule"
components: ["shared/review-loop"]
evidence: ["transcript read"]
watches: []
proof: ["2026-12-22: a subagent wrote the round-two prompt lines for both cases from the new text; with an empty diff before the fix it wrote the one line and no diff, and otherwise the full line and the diff"]
unmeasured: "One dry run of the prompt text. The clause that names the file not to save was added after that run, which had asked for it."
---

## Change

Step 3 of `_shared/review-loop.md` gives the short line when the tree matched the base before the fix.

Rule files: `claude/.claude/skills/_shared/review-loop.md`.

## Evidence

Seen in one user session of 2026-12-22, read by /hillclimb.

## Result

The reviewer reads that diff once, from `git diff <base>`.

## Watch

-

## Back-out

Revert this commit.
