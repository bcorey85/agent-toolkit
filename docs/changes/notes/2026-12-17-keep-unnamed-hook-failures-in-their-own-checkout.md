---
type: "Change"
change_type: "fixed"
title: "Keep unnamed hook failures in their own checkout"
description: "A branch recap ignores unnamed hook failures known to come from another checkout."
generated: {"by": "claude-code/gpt-6.3-astra", "at": "2026-12-17T22:55:31-06:00"}
seq: 3
origin: "session-report"
kind: "fix"
components: ["script/branch-facts", "script/log-branch-row"]
evidence: ["census"]
watches: []
test: "tests/scripts/test_log_branch_row.py::LogBranchRowTest.test_an_overlapping_unnamed_hook_failure_from_a_sibling_worktree_is_not_attributed"
queue: "444"
---

## Change

An unnamed hook failure now carries the checkout root in the local failure log only. The recap excludes it when the two checkout roots are known and differ. Named failures still match by branch, and unresolved or older unnamed records still match by time window.

## Evidence

An ambiguous detached checkout shared a base with two branches. The original recap attributed the same failure to both during overlapping activity.

## Result

The new command regression failed before the fix and passed after it. A linked-worktree probe with a nested working directory kept the hook flag in the originating checkout and excluded it from its sibling. Unknown and legacy origins retained the flag. No checkout field appeared in the recap.

## Watch

Historical unnamed failures can still match more than one branch. The writer does not backfill a checkout it cannot establish.

## Back-out

Revert the hook, reader and regression together. The prior reader ignores the extra local field.
