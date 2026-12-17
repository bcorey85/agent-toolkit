---
type: "Change"
change_type: "fixed"
title: "Check pre-commit in the close check environment"
description: "Check applicable pre-commit runner availability before either close reviewer starts."
generated: {"by": "claude-code/gpt-6.3-astra", "at": "2026-12-16T23:02:08-06:00"}
seq: 9
origin: "user"
kind: "procedure-rule"
components: ["skill/close-branch", "script/close-state"]
evidence: ["procedure run"]
watches: []
proof: ["Draft linked-worktree run /tmp/close772-proof.log: applicable config with no available runner refused; a working runner in the check PATH passed. The no-change check passed without running hooks."]
queue: "772"
---

## Change

In `claude/.claude/skills/close-branch/SKILL.md`, use the repo check environment and the existing pre-commit runner resolver before dispatch. This does not run or replace the actual check.

## Evidence

Draft linked-worktree run /tmp/close772-proof.log: applicable config with no available runner refused; a working runner in the check PATH passed. The no-change check passed without running hooks.

## Result

A missing prerequisite stops close before reviewer work; actual check failures still surface in the review loop.

## Watch

-

## Back-out

Revert the change with its linked procedures and tests.
