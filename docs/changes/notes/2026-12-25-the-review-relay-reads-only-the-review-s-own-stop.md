---
type: "Change"
change_type: "fixed"
title: "The review relay reads only the review's own stop"
description: "code_relay.py reads only review-stop.md, so an old /code stop is never shown as a review's result."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T01:35:17-06:00"}
seq: 3
origin: "session-report"
kind: "fix"
components: ["skill/review", "skill/review-findings", "skill/cc", "skill/pr-comments"]
evidence: ["real run"]
watches: []
test: "tests/scripts/test_code_relay.py::RelayTest.test_a_review_stop_moved_aside_by_write_stop_is_not_replaced_by_an_older_stop"
---

## Change

`scripts/code/code_relay.py` read `stop.md` too, from the time /code ran in a fork. /code now stops in the main session, and only /review, /cc and /pr-comments call the relay. It reads `review-stop.md` and its moved-aside copy, nothing else. Gone with it: the repo path put into a /code resume line, the check against the phase start, `lib/code_stop_record.py` (its record had no reader), and their tests.

## Evidence

real run: in a scratch repo, a findings review that ended early and wrote no stop made the relay print the old "Phase 2 complete" stop as new.

## Result

The same case now exits 1 and says to relay the skill's own result.

## Watch

-

## Back-out

Revert the commit.
