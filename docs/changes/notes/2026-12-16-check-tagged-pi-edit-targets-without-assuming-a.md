---
type: "Change"
change_type: "fixed"
title: "Check tagged Pi edit targets without assuming a path argument"
description: "The Pi path guard reads tagged edit targets from Hashline and refuses protected or ambiguous targets before editing."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-16T21:09:46-06:00"}
seq: 4
origin: "session-report"
kind: "fix"
components: ["script/protected-paths"]
evidence: ["local replay"]
watches: []
test: ""
queue: "768"
---

## Change

The protected-paths extension checks each tagged source and move destination with the installed Hashline parser. It keeps the ordinary path checks for standard tool calls.

## Evidence

A coder and its parent reproduced the undefined path error. An isolated Pi SDK replay exercised relative and absolute paths, protected later sections, moves, removals, symlinks, differing working directories and unavailable parser metadata.

The Pi SDK replay also confirmed that `MV Move:` and `MV ***` normalize to empty destinations and are blocked, leaving the dummy files unchanged.

## Result

Permitted tagged edits reach the applier instead of crashing the guard. Protected or ambiguous targets stop the entire call. Stock Hashline on Node still fails downstream because its Bun.hash polyfill is not callable. No runtime workaround ships.

## Watch

-

## Back-out

Revert the protected-paths extension change.
