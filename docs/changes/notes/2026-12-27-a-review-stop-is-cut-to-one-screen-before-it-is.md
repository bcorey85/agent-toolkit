---
type: "Change"
change_type: "fixed"
title: "A review stop is cut to one screen before it is written"
description: "The review fork cuts its stop to one screen when it writes it, so a word-for-word relay no longer breaks the one-screen rule."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-27T23:39:32-06:00"}
seq: 14
origin: "session-report"
kind: "fix"
components: ["skill/review"]
evidence: ["code read"]
watches: []
queue: "1087"
---

## Change

Pair 18 of agent-evals #1087. `claude/.claude/skills/_shared/fork-runner.md` § Ending the run hands back: a stop that overflows a screen is saved whole under `## Stop` in the loop's state file, then cut as `display.md` says, and names that file. Both review skills end through this section. The relay stays word for word.

## Evidence

The relay (`code_relay.py`) orders the stop word for word, `display.md` allows 30 lines, and the stop lists every finding on a line of its own. No failure observed.

## Result

A long review ends with a stop that fits the screen: every ask, blocker and failed check on its own row, the rest in the named file. Not measured.

## Watch

Nothing.

## Back-out

Revert the commit.
