---
type: "Change"
change_type: "changed"
title: "A file read only in part no longer stops the review"
description: "A file counts as unread only when a reviewer did not read its diff. A file read in part is named in the last message, but starts no second read and does not block credit."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T18:28:49-06:00"}
seq: 24
origin: "session-report"
kind: "user-rule"
asked: "2026-12-24: the user accepted that 2.0.0 ships this change without proof, and that work on the flow goes on after it. That a file read in part is no longer asked for is a ruling of the lead session the same day, not of the user"
components: ["shared/review-loop", "skill/close-branch", "skill/review-run", "skill/review-findings"]
evidence: ["user rule", "work log"]
watches: []
unmeasured: "No review has run with the new text yet. The numbers under Evidence come from runs with the old one."
---

## Change

- `_shared/review-loop.md` Step 4: a file of the round is unread only when the reviewer did not read its whole diff. It is asked for once, then goes into round 2, and a file still unread after that is named under `unread` and blocks the credit.
- A file whose diff was read, but not the rest, goes under a new result line, `read_in_part`. It is not asked for, starts no round 2 and does not block credit. `review-run` and `review-findings` pass the line on.
- `skills/close-branch/SKILL.md` says the same: the code-reviewer names both kinds apart, round 2 covers only unread diffs, and the last message lists both.
- Reviewers still read the callers and the context that a finding needs.

## Evidence

- A documentation reviewer that read a file only in part stopped a close that had no other open problem.
- Over all trial runs of the new flow, the request to read partly read files in full was sent 13 times and cost about 8.42 dollars, 5.29 of them in one close. It brought one rename, one test and one ungraded test gap, and no bug.

## Result

A close no longer pays for a full read of files whose diff was read. An autonomous close still stops at a file whose diff nobody read after round 2.

## Watch

-

## Back-out

Revert the commit.
