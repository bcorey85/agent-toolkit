---
type: "Change"
change_type: "changed"
title: "Move the /code fork stop-file check into its own SubagentStop hook"
description: "The /code fork's stop-file check runs as its own SubagentStop hook (matcher code-fork) instead of inside the shared review check."
generated: {"by": "claude-code/claude-sonnet-5-5", "at": "2026-12-15T09:11:50-06:00"}
seq: 2
origin: "session-report"
kind: "fix"
components: ["script/fork-review"]
evidence: ["reproduction"]
watches: []
test: "tests/scripts/test_fork_review_gate.py::ForkReviewGateTests.test_resumed_phase_cannot_hand_back_a_tick_in_place_of_its_new_stop"
---

## Change

`claude/.claude/scripts/gates/fork_stop_check.py` is a new SubagentStop hook, matcher `code-fork`, registered in `claude/.claude/settings.json`. It runs the stop-file check from `2026-12-13-check-the-current-code-stop-independently-of-phase.md`. `claude/.claude/scripts/lib/fork_review.py` `missing_review_reason` again returns only review gaps, so `gates/turn_end_gate.py` and `code/coder_gate.py` no longer check the stop file. The SubagentHandback path now checks only review. The user ruled the split on 2026-12-15, so the check shows up as a settings difference that the #157 Contrast 2 bench can declare as its one variable.

## Evidence

The resumed-tick replay that the 2026-12-13 note describes now blocks in the new gate and passes the turn-end gate. A valid stop written after the coder passes both gates.

## Result

The median latency over 20 runs, on a code-fork SubagentStop event that reaches the stop check, was 63.1 ms against 7.7 ms for bare `python3 -c pass`. The hook fires only when a code-fork stops. The check's effect on hand-back delivery is measured by the #157 Contrast 2 round.

## Watch

Look for false blocks after a good stop Write in linked worktrees, and for a code-fork that gets two block messages on one stop.

## Back-out

Remove the `code-fork` SubagentStop group from settings.json and the gate file.
