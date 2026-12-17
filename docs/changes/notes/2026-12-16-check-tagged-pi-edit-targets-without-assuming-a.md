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

An isolated Pi SDK replay checked removals and both ends of moves against the resolved parent plus the original filename. With an alias into a dummy `.ssh` directory and a final symlink pointing out to a permitted file, the guard blocked the protected entry whether visible from Pi's working directory or from the process working directory. The dummy files and symlink stayed unchanged.

With different working directories, the SDK replay blocked a removal and moves whose source or destination resolved to different entries pointing to the same file. The guard allowed removals and moves when both working directories resolved to the same entries, and allowed a content-only edit through different entries pointing to the same file.

## Result

Permitted tagged edits reach the applier instead of crashing the guard. Protected or ambiguous targets stop the entire call. Stock Hashline on Node still fails downstream because its Bun.hash polyfill is not callable. No runtime workaround ships.

## Watch

-

## Back-out

Revert the protected-paths extension change.
