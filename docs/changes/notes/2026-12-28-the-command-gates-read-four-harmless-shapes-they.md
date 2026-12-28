---
type: "Change"
change_type: "fixed"
title: "The command gates read four harmless shapes they refused"
description: "Four common harmless command shapes are read instead of refused."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-28T17:05:05-06:00"}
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

- A heredoc body line that starts with the closing word is read as body.
- A function that runs its arguments, and a program path built from a variable the command sets, are judged by the program they run.
- zsh split, join and case flags, `$=x`, `$^x`, the plain glob qualifiers and a `$` before `)` are read. Flags and qualifiers that run code stay refused.
- A bare `==` word is read.
- Where a word can expand to nothing, the command is judged with it and without it. A form that cannot be told from the text stays refused.

## Evidence

reproduction

## Result

The replay corpus rows for each shape hold: the harmless ones pass and the denied programs are refused.

## Watch

-

## Back-out

Revert the commit.
