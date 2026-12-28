---
type: "Change"
change_type: "fixed"
title: "The build and the close follow one rule on who may change an AC"
description: "coder-core and /close-branch no longer send every AC change to the user; both follow /code § Plan impacts, which goes by who wrote the AC."
generated: {"by": "antigravity/gemini-neon", "at": "2026-12-28T04:08:00Z"}
seq: 4
origin: "session-report"
kind: "fix"
queue: "1087"
components: ["skill/coder-core", "skill/close-branch"]
evidence: ["code read"]
watches: []
---

## Change

- `claude/.claude/skills/coder-core/SKILL.md` (§ PLAN-IMPACT findings): replaced "For any other value, ask the user" with "Otherwise stop dependent work and report it", leaving routing to `/code` § Plan impacts.
- `claude/.claude/skills/close-branch/SKILL.md` (Steps 3, 5, 6): who may change an AC is now read from `/code` § Plan impacts, by who wrote it, in place of a second rule that sent every change to the user.

## Evidence

The two texts read side by side (`skills/coder-core/SKILL.md` vs. `skills/code/SKILL.md`, and `CLAUDE.md` vs. `skills/close-branch/SKILL.md`). No failure observed.

## Result

The build and the close ask the same person about the same change. Any change to an AC that the user or a tracker wrote still needs the user, a new wording included. Not measured.

## Watch

Nothing.

## Back-out

Revert the commit.
