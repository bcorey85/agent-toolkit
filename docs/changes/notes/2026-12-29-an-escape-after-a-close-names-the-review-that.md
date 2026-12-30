---
type: "Change"
change_type: "fixed"
title: "An escape after a close names the review that missed it"
description: "An escape found after a close can be traced to the review that missed it, because the structure review's run now stores the commit it was compared with."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-29T23:23:14-06:00"}
seq: 17
origin: "session-report"
kind: "fix"
components: ["skill/refactor", "skill/close-branch", "script/log-escape"]
evidence: ["session-report"]
watches: []
test: "tests/scripts/test_refactor_flow.py::RefactorFlowTest.test_branch_prep_records_the_review_base_for_escape_attribution"
unmeasured: "No close at work has run with it."
queue: "1129"
---

## Change

- The run row that `refactor_flow.py branch-prep` prints for the structure reviewer gives the writer `diff_base`, the merge base, in place of a ready line count. The writer measures the size itself, untracked files included. With `--head`, and for a folder audit, the row still gives the count.
- `log_escape.py` no longer says that a run holds no `diff_base` when the credit has no run at all.

## Evidence

Issue #1129, from work: after `/close-branch` recorded its credit, `log_escape.py` exited 4 on a later finding, and the row was written without the reason of the miss. Of the close's rows only the structure reviewer's had no `diff_base`.

## Result

The same close in a throwaway repo: exit 4 and no reason before; after, exit 0, with `not-reviewed` for a file outside the diff and `overlooked` for one inside it. The new test fails on the old code.

## Watch

A credit with no run in its window still cannot be traced: `log_escape.py` exits 4 and names it. The close does not warn of that yet.

## Back-out

Revert the commit.
