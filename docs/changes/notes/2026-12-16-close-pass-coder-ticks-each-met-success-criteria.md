---
type: "Change"
change_type: "changed"
title: "Close-pass coder ticks each met Success Criteria box with evidence"
description: "Both skills/code/SKILL.md and _shared/closing-phases.md now tell the close-pass coder to tick each open Success Criteria box whose check passed and write one line of evidence under it."
generated: {"by": "antigravity/gemini-4-neon", "at": "2026-12-16T22:53:42-06:00"}
seq: 2
origin: "session-report"
kind: "procedure-rule"
components: ["skill/code", "shared/closing-phases"]
evidence: ["procedure run"]
watches: []
proof: ["agent-toolkit PR #48: fork_close_pass.py checks open criteria boxes on close-pass tick; skills/code/SKILL.md step 2 and _shared/closing-phases.md now instruct the first close-pass coder to tick met boxes with evidence instead of leaving them open for SubagentStop to reject."]
queue: "42"
---

## Change

Updated `claude/.claude/skills/code/SKILL.md` (step 2, closing-phase bullet) and `claude/.claude/skills/_shared/closing-phases.md` (line 13) so the close-pass coder dispatched after `/close-branch` finishes with no open findings ticks (`[x]`) each open Success Criteria box whose check passed and writes one line of evidence under it before `plan_edit.py tick` runs.

## Evidence

Procedure rule naming the exact step the close-pass coder performs to satisfy `fork_close_pass.py` on the first pass without triggering an extra SubagentStop coder dispatch.

## Result

The close-pass coder receives explicit instructions to tick met Success Criteria boxes alongside writing evidence lines, eliminating the extra coder round previously required when boxes stayed unchecked.

## Watch

-

## Back-out

Revert the edits to `claude/.claude/skills/code/SKILL.md` and `claude/.claude/skills/_shared/closing-phases.md`.
