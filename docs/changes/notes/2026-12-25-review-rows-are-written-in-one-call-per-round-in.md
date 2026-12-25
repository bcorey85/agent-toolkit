---
type: "Change"
change_type: "fixed"
title: "Review rows are written in one call per round, in both texts"
description: "The two texts on review rows agree: one plain command per row, all rows of a round in one Bash call."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T00:12:45-06:00"}
seq: 4
origin: "session-report"
kind: "fix"
components: ["skill/refactor", "skill/close-branch"]
evidence: ["docs"]
watches: []
test: ""
---

## Change

`skills/_shared/refactor-rows.md` asked for one Bash call per row, while `skills/_shared/review-loop.md` asks for all rows of a round in one call. The close reads both. The first now says what the second says.

## Evidence

docs: the two files, read side by side.

## Result

Fewer calls for the same rows. The commands themselves are unchanged.

## Watch

-

## Back-out

Revert the commit.
