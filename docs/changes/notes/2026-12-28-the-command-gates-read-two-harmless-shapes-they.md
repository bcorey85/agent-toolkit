---
type: "Change"
change_type: "fixed"
title: "The command gates read two harmless shapes they refused"
description: "Two common harmless command shapes are read instead of refused."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-28T17:54:31-06:00"}
seq: 29
origin: "work-count"
kind: "fix"
components: ["script/bash-safety-gate", "script/git-discipline-gate"]
evidence: ["reproduction"]
watches: []
test: "tests/scripts/test_gate_replay.py::GateReplayTest.test_working_tree_meets_every_corpus_label"
queue: "784"
---

## Change

- In a command with a single plain heredoc (`<<E`, `<< 'E'` or `<<"E"`, outside substitutions and functions, no body line ending in a backslash), a body line that starts with the closing word is read as body. Every other heredoc form, and every command with a carriage return, is read as before.
- A bare `==` word is read as an ordinary word, and no longer takes the text after it into that word.

## Evidence

reproduction

## Result

The replay corpus rows for each shape hold: the harmless ones pass and the denied programs are refused.

## Watch

-

## Back-out

Revert the commit.
