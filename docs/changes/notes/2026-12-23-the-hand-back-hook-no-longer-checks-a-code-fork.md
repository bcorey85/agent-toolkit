---
type: "Change"
change_type: "removed"
title: "The hand-back hook no longer checks a code-fork"
description: "Only the SubagentStop hook checks a code-fork's end; the SubagentHandback copy of the two checks is gone."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-23T17:34:07-06:00"}
seq: 11
origin: "user"
kind: "user-rule"
components: ["script/coder-gate", "script/fork-review", "script/fork-close-pass"]
evidence: ["2026-10-18-hook-gate-on-coder-stop-the-block-lands-after-the"]
watches: []
asked: "2026-12-23: cut the hand-back copy of the code-fork end checks and keep the stop hook, accepting what is lost"
---

## Change

`coder_gate.py hook` judges only coders. `turn_end_gate.py` on SubagentStop is the one hook that runs the review check and the close-pass check of a code-fork. The work machine runs Claude Code 2.1.353 or newer.

The user ruled this on 2026-12-23 and accepted two losses:

- The stop hook blocks once and then fails open: a second stop passes. The hand-back copy refused every try.
- A crash of the review check in the stop hook passes the code-fork. The hand-back copy failed closed on it.

## Evidence

A smoke on 2026-12-23 showed that on Claude Code 2.1.357 a SubagentStop block holds a hand-back and the subagent goes on, 13 of 13.

## Result

Not measured after the change.

## Watch

-

## Back-out

Revert the commit.
