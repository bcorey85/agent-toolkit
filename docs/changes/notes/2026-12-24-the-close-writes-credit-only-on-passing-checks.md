---
type: "Change"
change_type: "changed"
title: "The close writes credit only on passing checks with no open must-fix"
description: "Credit is written only when the changed parts' checks pass and no must-fix finding is open."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-24T16:49:01-06:00"}
seq: 16
origin: "user"
kind: "user-rule"
components: ["skill/close-branch"]
evidence: ["user-rule", "unproven"]
watches: []
asked: "2026-12-24: make the close of a branch cost less time and money with the same review quality"
unmeasured: "No full close has run on the new text; real runs before and after are still to come."
---

## Change

One line in the close says when to write the credit row, because the merge gate and the push check read it as reviewed. No script checks it. A branch with a failing check does not land, and the row is written when a close ends after the fix.

## Evidence

Two real runs: the close was more than half of each run.

## Result

Credit is written only when the changed parts' checks pass and no must-fix finding is open.

## Watch

Review escapes, naming drift and reflect findings on branches closed this way.

## Back-out

Revert the commit that carries this note.
