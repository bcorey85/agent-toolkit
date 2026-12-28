---
type: "Change"
change_type: "fixed"
title: "The command gates read a later line as its own command"
description: "A command the grammar folded into the line above it is now judged as its own command."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-28T14:25:17-06:00"}
seq: 28
origin: "session-report"
kind: "fix"
components: ["script/bash-safety-gate", "script/git-discipline-gate"]
evidence: ["reproduction"]
watches: []
test: "tests/scripts/test_gate_replay.py::GateReplayTest.test_working_tree_meets_every_corpus_label"
---

## Change

- The shared Bash reader splits a line the grammar had folded into the command above it, so the gates judge that line.
- The Bash safety gate and the git discipline gate also judge the unsplit reading, and block when either one does.

## Evidence

reproduction

## Result

The replay corpus rows for this shape are refused, and the harmless ones pass.

## Watch

-

## Back-out

Revert the commit.
