---
type: "Change"
change_type: "fixed"
title: "Stage runs without staging when asked only what to read"
description: "Stage adds --no-stage when the user only asks what to read, so a reading-order request leaves the index untouched."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-18T19:55:12-06:00"}
seq: 1
origin: "session-report"
kind: "procedure-rule"
components: ["skill/stage"]
evidence: ["procedure run"]
watches: []
proof: ["2026-12-18: frozen Stage command run twice on identical disposable TypeScript worktrees (index tree 58f5a036, same diff hash), recorded in agent-evals proposals/2026-12-18-claude-measured-effects.md: --run --no-stage left the index identical; --run changed it to 47000ea4 by staging src/index.ts."]
queue: "790"
---

## Change

In `claude/.claude/skills/stage/SKILL.md` Phase 1, add `--no-stage` when the user only asked what to read, as well as when the `no-stage` argument was given. The description and its triggers are unchanged.

## Evidence

The support census flagged that "what should I read" selects a skill whose default run stages eligible files. The paired command run shows `--no-stage` is the difference between a reading order and a changed index. No inadvertent staging incident was observed.

## Result

A request for a reading order alone runs the classifier and report without staging. This checks the command, not how often the skill triggers.

## Watch

-

## Back-out

Revert the Phase 1 line.
