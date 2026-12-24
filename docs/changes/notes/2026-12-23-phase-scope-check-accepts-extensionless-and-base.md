---
type: "Change"
change_type: "fixed"
title: "Phase scope check accepts extensionless and base-relative file names"
description: "The phase-end scope check no longer lists a file as unnamed when the phase names it with no extension or relative to a base folder."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-23T14:58:13-06:00"}
seq: 9
origin: "session-report"
kind: "fix"
components: ["script/phase-scope"]
evidence: ["session-report"]
watches: []
test: "tests/scripts/test_phase_scope.py::PhaseScopeTest.test_extensionless_and_base_relative_names_cover_their_files"
queue: "1017"
---

## Change

`phase_scope.py` now checks each changed file against the backticked spans of the current and earlier phases. A span names a file when, without a line suffix, it is the repo path, or it holds a `/` and the path ends with it at a `/` boundary. A dependency file still needs its exact path.

## Evidence

A phase named files with no extension, and another named files relative to a base folder. The check listed both as unnamed.

## Result

Named files are left out of the list. A bare file name covers only a file at the repo root.

## Watch

-

## Back-out

Revert the commit.
