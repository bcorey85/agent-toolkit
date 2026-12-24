---
type: "Change"
change_type: "changed"
title: "/commit pulls before it pushes"
description: "/commit pushes through push_branch.py, which pulls before it pushes."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T08:48:35-06:00"}
seq: 5
origin: "user"
kind: "procedure-rule"
components: ["skill/commit"]
evidence: ["procedure run"]
watches: []
proof: ["push_branch.py push of 40debc9a on fix/reflect-audit-findings, 2026-12-24: allowed true, pushed true"]
---

## Change

- `/commit` (`claude/.claude/skills/commit/SKILL.md`) pushes through `push_branch.py`. It now pulls first, refuses a protected branch outside a direct-edit repo, and stops when the remote moved while tracked files have uncommitted changes. `+no-push` and the worktree exception stay.

## Evidence

A whole-repo `/reflect` audit. The global rule already sent every push through `push_branch.py`.

## Result

The push of commit 40debc9a ran the command that `/commit` now names and printed `"allowed": true` and `"pushed": true`.

## Watch

-

## Back-out

Revert the commit.
