---
type: "Change"
change_type: "changed"
title: "A close with no logged review warns"
description: "loop_credit.py warns when a close names reviewers but no review run is logged for its credit."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-30T07:23:37-06:00"}
seq: 2
origin: "session-report"
kind: "user-rule"
components: ["script/loop-credit"]
evidence: ["replay", "work sighting"]
watches: []
test: ""
asked: "2026-12-30: the user approved a warning in loop_credit.py for a review that was never logged"
unmeasured: "No session has closed a branch with it yet. The cases below ran in a throwaway repo"
queue: "1129"
---

## Change

- **A credit with no logged review warns.** `loop_credit.py record` with reviewers named now looks for their runs the way `log_escape.py` will. When it finds none, it says so on stderr and names the step: log each reviewer's run row, then record the credit again. The credit is written and the exit code is 0 as before. It stays silent when telemetry is off.

## Evidence

- On a work machine an escape after a close was logged without its review run, because the credit had none in its window. Nothing had said so at the close.

## Result

The real scripts ran in a throwaway repo:

| Case | Before | After |
|---|---|---|
| Review run logged, then credit | silent | silent |
| No run logged since the last credit | silent | warns, credit recorded |
| Run logged after the warning, credit recorded again | silent | silent |
| Review log cannot be read | silent | says it cannot check, credit recorded |

**Tried and left out:** a line in `display.md` that frees a subagent's report to its session from the one-screen limit. The rule meter ran a review of a file with 40 known defects, four times with the line and four times without. Every report named all 40 and ran from 121 to 230 lines, so the limit does not cut these reports today. Two more runs each, with a prompt that asked for a quick rundown, gave the same.

## Watch

A warning on a close whose reviewers did log their runs would be a fault in the window that `lib/credited_review.py` reads.

## Back-out

Revert the commit. No stored row changes shape.
