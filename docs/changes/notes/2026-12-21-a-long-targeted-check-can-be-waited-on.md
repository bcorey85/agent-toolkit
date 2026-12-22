---
type: "Change"
change_type: "added"
title: "A long targeted check can be waited on"
description: "code_wait.py check starts a targeted check in the background, joins or restarts it, and waits on it across Bash calls."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-21T22:09:50-06:00"}
seq: 12
origin: "user"
kind: "fix"
components: ["script/code-wait", "script/fork-review", "shared/review-loop", "skill/code"]
evidence: ["census"]
watches: []
test: "tests/scripts/test_code_wait.py::CheckWaitTest.test_a_second_check_call_joins_and_returns_the_check_s_exit_code"
queue: "915"
---

## Change

`code_wait.py check` starts `full_check.py --targeted` outside the Bash call and waits on it. Exit 4 means it still runs. A second flagged call of the same base, plan and phase joins it, or stops it and starts again when the code moved. The fork hand-back gate reads consecutive check calls as one check. The tick message, the /code resume step and review loop Step 5.4 use the new form.

## Evidence

census

## Result

Not measured yet.

## Watch

-

## Back-out

Revert the change.
