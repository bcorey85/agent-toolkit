---
type: "Change"
change_type: "fixed"
title: "Orchestration limits sibling worktrees to non-bare repos"
description: "orchestration.md now scopes sibling worktree paths to non-bare repos so bare-layout repos follow CLAUDE.md's inside-<dir>/<name> layout."
generated: {"by": "antigravity/gemini-neon", "at": "2026-12-28T04:10:00Z"}
seq: 6
origin: "session-report"
kind: "fix"
queue: "1087"
components: ["rule/orchestration"]
evidence: ["code read"]
watches: []
---

## Change

- `claude/.claude/orchestration.md` (§ Git): narrowed "create every worktree as a sibling of the repo" to "outside a bare-layout repo, create every worktree as a sibling".

## Evidence

The two texts read side by side (`CLAUDE.md` placing manual worktrees inside `<dir>/<name>` for bare-layout repos vs. `orchestration.md` placing every worktree as a sibling). No failure observed.

## Result

Manual worktrees in bare-layout repos follow `CLAUDE.md`; non-bare repos keep sibling worktrees. Not measured.

## Watch

Nothing.

## Back-out

Revert the commit.
