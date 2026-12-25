---
type: "Change"
change_type: "fixed"
title: "A file read in round one no longer blocks the credit of round two"
description: "Round two asks for the diff of every owned file; one that all of round one read and no fix changed is not unread."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T09:50:47-06:00"}
seq: 10
origin: "session-report"
kind: "fix"
components: ["skill/review-loop"]
evidence: ["docs"]
watches: []
test: ""
---

## Change

`skills/_shared/review-loop.md` said two things about round two. The reviewer's prompt named the fix diff as the thing to read, while Step 4 gave no credit when a reviewer had not read the whole diff of any file of the round. A reviewer that did what the prompt said ended the loop without credit.

The prompt now says: the fix diff first, then the whole diff of each owned file. And Step 4 no longer calls a file unread when no fix changed it and every reviewer of round one read its diff. A file that one of them left unread still has to be read.

## Evidence

docs: the two steps, read side by side, after a findings run that ended without credit for that reason.

## Result

Not run. In the two second rounds since 2.0.0 every reviewer read every file, so neither text was tried there.

## Watch

-

## Back-out

Restore the round-two line of Step 3 and the first paragraph of Step 4 in `review-loop.md` from release 2.2.0.
