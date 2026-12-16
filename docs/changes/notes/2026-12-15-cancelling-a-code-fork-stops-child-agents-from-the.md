---
type: "Change"
change_type: "fixed"
title: "Cancelling a /code fork stops child agents from the caller via fork_children.py"
description: "Cancelling a /code code-fork stops live child agents from the calling session via fork_children.py instead of asking the fork to TaskStop its own children."
generated: {"by": "antigravity/gemini-4-neon", "at": "2026-12-15T22:55:07-06:00"}
seq: 6
origin: "session-report"
asked: "2026-12-16: the user told the orchestrating session to merge every non-bench queue item, these fixes included, for the morning toolkit release."
kind: "procedure-rule"
components: ["skill/code", "agent/code-fork"]
evidence: ["procedure run"]
watches: []
proof: ["2026-12-15: fork_children.py lists live child agent ids and stops a running review loop (test_fork_children.py passes); a work session confirmed TaskStop from inside a code-fork on its own coder is refused by the harness."]
queue: "757"
---

## Change

`claude/.claude/skills/code/SKILL.md` (preamble `description`) now directs the calling session to `SendMessage` `stop`, run `python3 ~/.claude/scripts/code/fork_children.py <fork id>` to list live children and stop any review loop, `TaskStop` each live child id itself, and then `TaskStop` the code-fork. `claude/.claude/agents/code-fork.md` removes the refused child-`TaskStop` instruction and tells the fork to dispatch nothing further and stop immediately listing still-running child ids for the caller.

## Evidence

When a main session sent `stop` to a running `/code` fork, Claude Code refused the fork's `TaskStop` on its own coder while the skill told the main session to wait for a stop naming every child as stopped, leaving the coder editing files.

## Result

The calling session stops child agents directly by id using `fork_children.py`, and the fork exits immediately with its live child ids instead of stalling on a refused `TaskStop`.

## Watch

-

## Back-out

Revert the edits to `claude/.claude/skills/code/SKILL.md` and `claude/.claude/agents/code-fork.md`.
