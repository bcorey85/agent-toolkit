---
type: "Change"
change_type: "changed"
title: "A package with no type-check script gets a note, not a guessed tsc"
description: "The coder's hand-back gate no longer runs `tsc --noEmit` because a tsconfig.json exists; it says that no type check ran and what to do."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T14:25:00-06:00"}
seq: 7
origin: "session-report"
kind: "fix"
components: ["script/gate-commands", "script/check-discovery"]
evidence: ["stopped run"]
watches: []
queue: "1072"
---

## Change

- `gate_commands.py` and `check_discovery.py` run a package's own type-check script when it has one. With only a `tsconfig.json` they no longer add `tsc --noEmit`.
- The gate prints a line for each such package: no type check ran, check the changed files with the repo's own tool, and fix or report each error the base does not have.

## Evidence

On a Nuxt app whose frontend has no type-check script, the guessed command gave 120 errors on the untouched base. The phase check excuses old failures only for tests, so a finished phase could not be ticked and the run stopped.

## Result

Not measured yet.

## Watch

-

## Back-out

Revert the commit.
