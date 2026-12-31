---
type: "Change"
change_type: "removed"
title: "The text for the four old closing phases is gone"
description: "The text on plans that end in Refactor pass, Test audit, Verify pass and Recap is gone; one close pass replaced them on 2026-11-04."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-31T12:43:37-06:00"}
seq: 3
origin: "user"
kind: "fix"
components: ["shared/closing-phases", "skill/code"]
evidence: ["work logs"]
watches: []
searched: {"by": "a search agent that did not write the texts", "others": ["skills/close-branch/SKILL.md stays: runs in place of the Recap phase of such a plan, without a word on it"]}
queue: "1151"
---

## Change

- `_shared/closing-phases.md`: the paragraph on the four older closing phases is deleted.
- `code/SKILL.md` step 2: the sentence on ticking the boxes of any other closing skill is deleted.

A plan of that kind that is still open runs its Refactor, Test audit and Verify phases as it words them, and `/close-branch` in place of its Recap. `scripts/lib/plan_format.py` still reads the four titles.

Files: `claude/.claude/skills/_shared/closing-phases.md`.

## Evidence

One close pass replaced the four on 2026-11-04. The work logs show the old closing skills last used on 2026-10-20. No open plan of that kind stands in the repos on the home machine. The logs cannot show that none is open at work.

## Result

88 words less.

## Watch

-

## Back-out

Revert the two passages.
