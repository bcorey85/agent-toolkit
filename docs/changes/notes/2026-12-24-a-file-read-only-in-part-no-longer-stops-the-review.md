---
type: "Change"
change_type: "changed"
title: "A file read only in part no longer stops the review"
description: "A file a reviewer still read only in part goes into round 2 and is then named as unread, in place of a stop without credit."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T18:28:49-06:00"}
seq: 24
origin: "session-report"
kind: "structured"
components: ["shared/review-loop", "skill/close-branch"]
evidence: ["work log"]
watches: []
unmeasured: "No review has run with the new text yet."
---

## Change

- `_shared/review-loop.md` Step 4: after one request to read the rest, a file still read in part goes into round 2 and does not stop the loop. The result block names what stays unread.
- `skills/close-branch/SKILL.md`: round 2 covers those files too, and the last message names each one still unread.

## Evidence

A documentation reviewer that read a file only in part stopped a close that had no other open problem.

## Result

The close goes on. Credit can now be recorded with a file unread, so the last message must name it.

## Watch

-

## Back-out

Revert the commit.
