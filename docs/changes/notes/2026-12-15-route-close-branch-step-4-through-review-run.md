---
type: "Change"
change_type: "fixed"
title: "Route close-branch Step 4 through review-run outside code-fork"
description: "Extend review-run with close-branch loop parameters and route close-branch Step 4 through review-run outside code-fork."
generated: {"by": "antigravity/gemini-4-neon", "at": "2026-12-15T22:55:31-06:00"}
seq: 7
origin: "session-report"
asked: "2026-12-16: the user told the orchestrating session to merge every non-bench queue item, these fixes included, for the morning toolkit release."
kind: "procedure-rule"
components: ["skill/close-branch", "skill/review-run", "agent/code-fork"]
evidence: ["procedure run"]
watches: []
proof: ["2026-12-15: review-run extends the existing Sonnet code-fork skill with close_check, ci_gate, criteria, lane, and state parameters; close-branch Step 4 invokes review-run outside code-fork and runs review-loop.md inline inside code-fork."]
queue: "756"
---

## Change

`claude/.claude/skills/review-run/SKILL.md` now accepts optional `close_check`, `ci_gate`, `criteria`, `lane`, and `state` inputs, writes `<run folder>/close-review-stop.md` (isolated from `code_relay.py` and `/review resume`) when `close_check=true` or `state=` is non-default, includes `round` and `criteria` under `action: done`, uses `/close-branch resume` as the `To go on:` line under `close_check=true`, and restores saved inputs on `resume state=<path>` (while bare `resume` stays bound to `review-loop.md` and `review-stop.md`). `claude/.claude/skills/close-branch/SKILL.md` adds `Write` to `allowed-tools` for `<run folder>/close-review-notes.txt`, defines `<run folder>` before the Step 1 `resume` fast path, routes Step 4 through `Skill("review-run")` outside a `code-fork` (forbidding delegation to a general-purpose agent) while keeping inline `_shared/review-loop.md` execution inside a `code-fork`, and stops before Step 5 on `action: ask` with `To go on: /close-branch resume <your ruling>` outside a `code-fork`. `claude/.claude/agents/code-fork.md` adds `/close-branch` review-loop steps to its description.

## Evidence

Without a fork entry for `/close-branch` Step 4, callers delegated the branch-exit loop to a general-purpose agent that ruled user asks itself and dispatched reviewers in the background.

## Result

`/close-branch` Step 4 runs under `review-run`'s `code-fork` rules (foreground dispatches, user asks returned untouched) without adding a duplicate skill.

## Watch

-

## Back-out

Revert `claude/.claude/skills/review-run/SKILL.md`, `claude/.claude/skills/close-branch/SKILL.md`, and the description line in `claude/.claude/agents/code-fork.md`.
