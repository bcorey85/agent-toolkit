---
type: "Change"
change_type: "changed"
title: "Targeted check reuses a finished command run"
description: "The targeted check reuses a gate command that already passed on the same tree and environment."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-21T21:01:21-06:00"}
seq: 7
origin: "user"
kind: "fix"
components: ["script/coder-gate"]
evidence: ["census"]
watches: []
test: "tests/scripts/test_targeted_review_check.py::CommandRunReuseTest.test_a_hand_back_pass_is_reused_after_a_plan_note"
queue: "915"
asked: "2026-12-21: the user asked for the test checks that keep rerunning (#915) to be fixed before morning"
---

## Change

The hand-back gate records each finished command that left the tree as it found it. `full_check.py --targeted` uses a recorded pass when the folder, command text, HEAD, tree and environment are the same, within 6 hours, and records its own finished steps. The evidence row lists what was reused.

A change only to git-ignored inputs, such as `.env` or `.venv`, does not stop reuse within those 6 hours.

## Evidence

census

## Result

Not measured yet.

## Watch

-

## Back-out

Revert the change; the record under the git dir is read by nothing else.
