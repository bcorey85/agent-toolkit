---
type: "Change"
change_type: "fixed"
title: "The command gates see the words after a carriage return"
description: "A carriage return in a command no longer hides the words after it from the gates."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-28T17:54:33-06:00"}
seq: 30
origin: "session-report"
kind: "fix"
components: ["script/bash-safety-gate", "script/git-discipline-gate"]
evidence: ["reproduction"]
watches: []
test: "tests/scripts/test_gate_replay.py::GateReplayTest.test_working_tree_meets_every_corpus_label"
queue: "784"
---

## Change

- The reader counts a line's end at the newline only, as the grammar does.
- A backslash before a carriage return and newline is read as the shells read it, so the next line is its own command. A command with more than 200 of these is refused as unreadable.

## Evidence

reproduction

## Result

The replay corpus rows for both shapes are refused.

## Watch

-

## Back-out

Revert the commit.
