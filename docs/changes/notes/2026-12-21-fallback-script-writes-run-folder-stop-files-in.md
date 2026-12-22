---
type: "Change"
change_type: "added"
title: "Fallback script writes run-folder stop files in bare-layout worktrees"
description: "Add scripts/code/write_stop.py as a Write fallback for bare-layout worktrees, sharing resume_review_gate.stop_write_deny_reason with fork_write_scope.py."
generated: {"by": "antigravity/gemini-neon", "at": "2026-12-21T21:58:59-06:00"}
seq: 11
origin: "session-report"
kind: "procedure-rule"
components: ["skill/code"]
evidence: ["issue #920"]
watches: []
proof: ["bare-layout scratch worktree run (2026-12-21): write_stop.py wrote .bare/worktrees/lane/code-phase/stop.md (exit 0) and denied a changed-source resume without review (exit 2)"]
queue: "920"
---

## Change

Added `claude/.claude/scripts/code/write_stop.py` accepting only a fixed allowlist of skill-owned run-folder file names (never a path), refusing empty stdin, writing to the current worktree's run folder, and sharing `resume_review_gate.stop_write_deny_reason` with `claude/.claude/scripts/gates/fork_write_scope.py`. Added a procedure line to `claude/.claude/skills/code/SKILL.md` to pipe into `write_stop.py` only when Write refuses a run-folder file with the worktree-isolation message.

## Evidence

Issue #920: in bare-layout worktrees, Claude Code's built-in worktree isolation refuses Write to `.bare/worktrees/<branch>/code-phase/stop.md`. Approved by kula (2026-12-21).

## Result

`code-fork` can update `stop.md` and other run-folder files in bare-layout worktrees without weakening `resume_review_gate`.

## Watch

-

## Back-out

-
