---
type: "Change"
change_type: "fixed"
title: "The close sends the test reviewer again"
description: "The close of a branch sends the test reviewer again, beside the code, structure and criteria reviewers. It had been cut on 24 December with no count of what it found."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-28T19:48:41-06:00"}
seq: 30
origin: "user"
kind: "user-rule"
components: ["skill/close-branch", "agent/test-reviewer", "agent/review-loop"]
evidence: ["user rule"]
watches: []
asked: "2026-12-28: the user objected twice that the test reviewer had been taken out of the close; its purpose is to catch tests that hold a bug in place"
unmeasured: "A bench that compares the close with and without this reviewer runs now. Its result can change the reviewer's text, or bring a cut back with evidence."
queue: "1100"
---

## Change

- `skills/close-branch/SKILL.md`, Step 2: `test-reviewer` goes out with the first reviewers, with `scope: cull`, when the branch changes a test file or the task has criteria. It looks first for a test that holds a wrong value in place, then for weak assertions, then for tests to delete.
- `skills/_shared/review-loop.md`: the two notes that said the close sends no test reviewer are gone.

## Evidence

- The cut of 24 December stands as one line in its change note, with no evidence for it. A cut needs a count from real work, and none was made.
- At work the reviewer brought 0.69 weak assertions a run that were then fixed, against 0.06 to 0.07 from the code reviewer. It rarely named a test that holds a bug in place, so for that kind its return alone is not the fix.

## Result

Not run on a real close yet.

## Watch

-

## Back-out

Revert the commit.
