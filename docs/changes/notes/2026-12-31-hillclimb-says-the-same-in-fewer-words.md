---
type: "Change"
change_type: "changed"
title: "Hillclimb says the same in fewer words"
description: "The hillclimb skill and its reader brief lost 367 words and no step, limit or safety line."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-31T12:43:28-06:00"}
seq: 2
origin: "user"
kind: "fix"
components: ["skill/hillclimb"]
evidence: ["code read"]
watches: []
searched: {"by": "a search agent that did not write the texts", "others": ["skills/hillclimb/SKILL.md stays: only its own words changed, no rule was added"]}
queue: "1151"
---

## Change

`skills/hillclimb/SKILL.md` and `reader-brief.md` say the same in fewer words. Descriptions of what a script prints and second statements of a rule are gone.

Files: `claude/.claude/skills/hillclimb/SKILL.md`, `claude/.claude/skills/hillclimb/reader-brief.md`.

## Evidence

The limit of all rule texts was full, and the breakdown page needed the room.

## Result

2,454 → 2,138 and 767 → 716 words.

## Watch

-

## Back-out

Revert the two files.
