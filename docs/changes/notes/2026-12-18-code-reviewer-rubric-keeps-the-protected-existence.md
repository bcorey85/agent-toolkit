---
type: "Change"
change_type: "fixed"
title: "Code reviewer rubric keeps the protected-existence exception"
description: "The condensed code-reviewer rubric grades a bare key, count or existence signal as core:S2 only when the facts do not protect existence, matching severity-core."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-18T19:55:13-06:00"}
seq: 2
origin: "session-report"
kind: "fix"
components: ["agent/code-reviewer"]
evidence: ["census"]
watches: []
test: ""
asked: "2026-12-18T22:02-06:00: The user approved the code-reviewer short rubric grading a protected-existence exposure as must-fix, matching severity-core."
queue: "790"
---

## Change

In `claude/.claude/agents/code-reviewer.md` Rubric, the core:M1 cell now reads "a bare key, count or existence signal alone is core:S2, unless the facts protect existence", and the core:S2 cell limits the existence-signal case to one "the facts do not protect". This restores the exception `skills/_shared/severity-core.md` core:M1 carries.

## Evidence

The combined audit (agent-evals proposals/2026-12-18-claude-combined-audit.md §2) found the condensed rubric assigned bare existence to core:S2 with no exception, while severity-core excepts cases where existence itself is protected. Two readers of the same finding could grade a disclosed yes/no on protected membership differently. The text mismatch is confirmed; no missed blocker was observed.

## Result

Both rubrics grade a protected-existence disclosure as core:M1 and an unprotected bare key, count or existence signal as core:S2.

## Watch

-

## Back-out

Revert the two rubric cells.
