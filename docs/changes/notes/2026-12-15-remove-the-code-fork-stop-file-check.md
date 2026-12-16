---
type: "Change"
change_type: "removed"
title: "Remove the /code fork stop-file check"
description: "Removed the /code fork stop-file check because the bench dropped it."
generated: {"by": "claude-code/claude-sonnet-5-5", "at": "2026-12-15T11:22:48-06:00"}
seq: 5
origin: "session-report"
kind: "fix"
components: ["script/fork-stop-check", "script/fork-review", "skill/code"]
evidence: ["reproduction"]
watches: []
test: "tests/scripts/test_fork_review_gate.py::test_incomplete_stop_followed_by_another_coder_is_sent_back"
---

## Change

Removed `claude/.claude/scripts/gates/fork_stop_check.py`, its stop tracking in `claude/.claude/scripts/lib/fork_review.py`, `fork_review_commands.py` and `fork_review_transcript.py`, and the matching prose in `claude/.claude/skills/code/SKILL.md`.

The turn-end review gate now forgets an incomplete stop when the fork dispatches another coder or ticks the phase. On origin/master it matched the stop only against the first coder dispatch. A fork could write an incomplete stop, code again or tick, and hand back unreviewed. The removed stop tracking had been closing that hole. `test_incomplete_stop_followed_by_another_coder_is_sent_back` and `test_incomplete_stop_followed_by_a_tick_is_sent_back` fail if either clear is removed. Kept by the orchestrating session's ruling, 2026-12-15.

## Evidence

#157 Contrast 2 smoke (2026-12-15): no control failure came from the stop-write fault, so the registration dropped the check. The review loop on this removal found the gate hole above (test:S1).

## Result

The /code fork no longer checks the stop file in its own stop hook, and an incomplete stop no longer excuses a later coder or tick from review.

## Watch

-

## Back-out

Restore the gate, the stop tracking and the SKILL.md sentences together.
