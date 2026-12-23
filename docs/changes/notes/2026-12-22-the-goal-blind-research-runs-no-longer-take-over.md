---
type: "Change"
change_type: "fixed"
title: "The goal-blind research runs no longer take over the herdr pane"
description: "A herdr pane keeps pointing at its own session after an eng-spec research run."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T23:17:42-06:00"}
seq: 18
origin: "session-report"
kind: "fix"
components: ["skill/eng-spec"]
evidence: ["session report"]
watches: []
test: "tests/scripts/test_goal_blind_research.py::TestGoalBlindResearch.test_the_headless_claude_gets_no_herdr_variables"
queue: "1000"
---

## Change

`skills/eng-spec/scripts/goal_blind_research.py` starts `claude -p` without any `HERDR_` variable. The herdr SessionStart hook exits when `HERDR_ENV`, `HERDR_SOCKET_PATH` or `HERDR_PANE_ID` is missing, so the headless run no longer reports its session for the caller's pane. No other script here starts a headless claude.

## Evidence

The hook reported each headless run's session id for the parent's pane, on every research run inside herdr.

## Result

A stand-in claude started by the script inside herdr saw 8 `HERDR_` variables before the change and none after.

## Watch

-

## Back-out

-
