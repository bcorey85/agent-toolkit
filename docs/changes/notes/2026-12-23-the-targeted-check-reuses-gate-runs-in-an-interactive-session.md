---
type: "Change"
change_type: "fixed"
title: "The targeted check reuses gate runs in an interactive session"
description: "The targeted check of a phase reuses the hand-back gate's test, lint and type runs although an interactive session gives the two different terminal size variables and PATH."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-23T13:45:00-06:00"}
seq: 6
origin: "session-report"
kind: "fix"
components: ["script/command-runs", "script/gate-env"]
evidence: ["one interactive session: the gate and the targeted check ran the same two commands on the same tree and HEAD and differed only in COLUMNS, LINES and the rm-guard folder on PATH"]
watches: []
test: "tests/scripts/test_gate_env.py::InteractiveSessionReuseTest.test_a_hand_back_pass_is_reused_from_the_bash_call_of_an_interactive_session"
queue: "1015"
---

## Change

The targeted check counts a hand-back gate run as made in the same environment when the two differ only in `COLUMNS` and `LINES`, which the gate had and the check does not, and in the harness's rm-guard folder on `PATH`. The guard folder is a folder named by 32 lowercase hex digits directly inside `rm-guard` of the Claude config folder. A command whose text names one of these still needs an identical environment, and so does a row the targeted check wrote. The full check and the targeted check compare environments as before when they reuse a base run.

## Evidence

In one interactive session the hand-back gate and the targeted check ran the same two commands on the same tree and HEAD. Their environments differed only in `COLUMNS` and `LINES`, which the gate had as a hook, and in the guard folder that the Bash tool puts on `PATH`. Reuse did work elsewhere: a headless bench run reused 24 gate runs.

## Result

In an interactive session the targeted check of an unchanged tree reuses the gate's runs. An edit, any other changed variable, another command text or another HEAD still makes them run again.

## Watch

-

## Back-out

Revert this change. The targeted check then runs the gate's commands again in an interactive session, and no saved state needs a repair.
