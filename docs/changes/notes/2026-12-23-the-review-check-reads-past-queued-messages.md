---
type: "Change"
change_type: "fixed"
title: "The review check reads past queued messages"
description: "The hand-back review check judges /code runs again when queued messages come ahead of the skill text."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-23T13:55:50-06:00"}
seq: 6
origin: "session-report"
kind: "fix"
components: ["script/fork-review"]
evidence: ["census"]
watches: []
test: "tests/scripts/test_fork_review_gate.py::ForkReviewGateTests.test_a_run_behind_queued_messages_with_no_review_is_sent_back"
---

## Change

`claude/.claude/scripts/lib/fork_review_transcript.py` skips the `queued_command` attachment records at the start of a code-fork transcript, then requires the /code skill text on the first other record. It does not search later records. A transcript with only queued records is not a /code run. The SubagentHandback and SubagentStop review checks, and the close pass check, read the fork through this function.

## Evidence

census

The harness now writes queued message records ahead of the skill text. The reader looked at the first record only, so it answered that the fork was not a /code run and the checks judged nothing.

/code runs judged before and after the fix, on real transcripts with bench runs left out, by skill timestamp:

| Day | Before | After |
| --- | --- | --- |
| 2026-12-19 | 0 of 6 | 6 of 6 |
| 2026-12-20 | 5 of 12 | 12 of 12 |
| 2026-12-21 | 1 of 12 | 12 of 12 |
| 2026-12-22 | 1 of 33 | 33 of 33 |
| 2026-12-23 | 2 of 20 | 20 of 20 |

## Result

A /code run behind queued messages is judged: one with a coder and no review is sent back.

## Watch

-

## Back-out

Revert this change. The checks then pass every /code run that starts with a queued message, and no saved state needs a repair.
