---
type: "Change"
change_type: "changed"
title: "A file read only in part no longer stops the review"
description: "A file a reviewer still read only in part goes into round 2; one still unread after it is named in the report and holds the credit."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T18:28:49-06:00"}
seq: 24
origin: "session-report"
kind: "user-rule"
asked: "2026-12-24: the user accepted that 2.0.0 ships this change without proof, and that work on the flow goes on after it"
components: ["shared/review-loop", "skill/close-branch"]
evidence: ["user rule", "work log"]
watches: []
unmeasured: "No review has run with the new text yet."
---

## Change

- `_shared/review-loop.md` Step 4: after one request to read the rest, a file still read in part goes into round 2 and does not stop the loop. The result block names what stays unread, without credit.
- `skills/close-branch/SKILL.md`: round 2 covers those files too, the last message names each one still unread, and no credit is recorded then.

## Evidence

A documentation reviewer that read a file only in part stopped a close that had no other open problem.

## Result

The close goes on to its full report. An autonomous close still stops at a file that round 2 left unread.

## Watch

-

## Back-out

Revert the commit.
