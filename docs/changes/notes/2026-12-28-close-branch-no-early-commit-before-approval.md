---
type: "Change"
change_type: "fixed"
title: "Close branch no longer commits kept files or refreshed tickets before Step 2"
description: "Step 1 of /close-branch leaves moved extra files and refreshed 00-ticket.md comments uncommitted on disk until Step 7 so an interactive close never commits before user approval."
generated: {"by": "antigravity/gemini-neon", "at": "2026-12-28T04:05:00Z"}
seq: 1
origin: "session-report"
kind: "fix"
queue: "1087"
components: ["skill/close-branch"]
evidence: ["code read"]
watches: []
---

## Change

- `claude/.claude/skills/close-branch/SKILL.md` (Steps 1 and 7): moved `extra_files` and refreshed `00-ticket.md` comments commit in Step 7 on a user close (before cleanup, after user approval) and keep committing before Step 2 only in an autonomous lane.

## Evidence

The two texts read side by side (`skills/close-branch/SKILL.md` Step 1 vs. Step 7 "Never commit or delete anything before the user approves, after the last message"). No failure observed.

## Result

Interactive closes keep refreshed ticket comments and moved files on disk for Step 2's snapshot and commit them only after user approval in Step 7. Not measured.

## Watch

Nothing.

## Back-out

Revert the commit.
