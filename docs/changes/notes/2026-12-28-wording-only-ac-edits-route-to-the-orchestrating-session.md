---
type: "Change"
change_type: "fixed"
title: "Wording-only AC edits route to the orchestrating session through close"
description: "coder-core delegates AC-impact routing to /code § Plan impacts, and /code and /close-branch let the orchestrating session rule on wording edits that change no result while keeping cuts and result-changing edits with the user."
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
- `claude/.claude/skills/close-branch/SKILL.md` (Steps 3, 5, 6): scoped user-only sign-off to cuts, behavior/verdict AC changes, and user/tracker ACs, routing session/plan wording that changes neither behavior nor verdict to the orchestrating session.

## Evidence

The two texts read side by side (`skills/coder-core/SKILL.md` vs. `skills/code/SKILL.md`, and `CLAUDE.md` vs. `skills/close-branch/SKILL.md`). No failure observed.

## Result

Editorial AC edits that change no verdict route to the orchestrating session in both `/code` and `/close-branch`; cuts and result-changing edits to user or tracker ACs still require user sign-off. Not measured.

## Watch

Nothing.

## Back-out

Revert the commit.
