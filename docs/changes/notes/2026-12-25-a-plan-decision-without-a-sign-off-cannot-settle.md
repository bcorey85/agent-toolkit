---
type: "Change"
change_type: "fixed"
title: "A plan decision without a sign-off cannot settle what a criterion means"
description: "The close asks the user before its fixes when the plan changed what a ticket criterion covers and no sign-off is recorded."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T11:34:11-06:00"}
seq: 15
origin: "session-report"
kind: "fix"
components: ["skill/close-branch", "agent/plan-verifier"]
evidence: ["real run"]
watches: []
test: ""
---

## Change

- `/close-branch`, Step 3: among what the user decides is now a change to a ticket criterion that the plan or its decision log made without the user's recorded sign-off.
- `plan-verifier`: a plan decision that breaks a criterion in one fair reading of its words counts as a reword. Without a sign-off the criterion is `missing`, and the report gives both readings.

## Evidence

real run: a close of a finished build on 2026-12-25. The plan had given two fields of a message new values, and the ticket says that the content of the message must keep working. The criteria checker named this in its first report, as a remark "not counted against a criterion", and left it out of the verdict. The close put it on its list as rejected, because the plan and its decision log state it. The checker repeated the remark in its last report, and the user was asked only after all checks, beside the request to commit. A no would have meant new fixes after the last review. An older version of the close had stopped for the same question on the same build.

## Result

Not metered. No close has run with the new words.

## Watch

-

## Back-out

Take both sentences out again.
