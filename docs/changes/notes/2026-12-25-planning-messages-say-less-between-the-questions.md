---
type: "Change"
change_type: "changed"
title: "Planning messages repeat less and promise no approval step"
description: "In /eng-spec the product is explained once, running work is named only when the user must wait or act, and no message promises a plan to approve."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T13:27:17-06:00"}
seq: 22
origin: "session-report"
kind: "fix"
components: ["skill/eng-spec"]
evidence: ["real run"]
watches: []
test: ""
---

## Change

Step 12c: the first message says which product it is and what the ticket adds, and a later one only after a long gap. A message says what still runs only when the user must wait for it or act. No message promises something to approve, because starting the build accepts the plan.

## Evidence

real run: in a planning conversation on 2026-12-25, ten of sixteen messages said what still ran, two explained the product again to a user who had been there all along, and two promised a plan to approve that was then called final.

## Result

Not measured.

## Watch

-

## Back-out

Revert the commit.
