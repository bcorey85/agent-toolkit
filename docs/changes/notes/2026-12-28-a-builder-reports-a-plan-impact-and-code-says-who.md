---
type: "Change"
change_type: "fixed"
title: "A builder reports a plan impact, and /code alone says who rules on it"
description: "coder-core no longer sends every AC change to the user; it stops dependent work and reports, and /code § Plan impacts says who rules."
generated: {"by": "antigravity/gemini-neon", "at": "2026-12-28T04:08:00Z"}
seq: 4
origin: "session-report"
kind: "fix"
queue: "1087"
components: ["skill/coder-core"]
evidence: ["code read"]
watches: []
---

## Change

- `claude/.claude/skills/coder-core/SKILL.md` (§ PLAN-IMPACT findings): replaced "For any other value, ask the user" with "Otherwise stop dependent work and report it", leaving routing to `/code` § Plan impacts.

## Evidence

The two texts read side by side (`skills/coder-core/SKILL.md` vs. `skills/code/SKILL.md`). No failure observed.

## Result

A change to an AC that a session wrote no longer goes to the user from a phase. The close still asks the user about every AC change. Not measured.

## Watch

Nothing.

## Back-out

Revert the commit.
