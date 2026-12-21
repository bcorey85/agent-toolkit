---
type: "Change"
change_type: "fixed"
title: "A test artifact the base run also creates no longer voids the receipt"
description: "A green targeted test step whose only change is new files the same command creates on the base commit has them removed and recorded as base_artifacts."
generated: {"by": "claude-code/claude-sonnet-5-5", "at": "2026-12-21T10:30:00-06:00"}
seq: 5
origin: "bench"
kind: "fix"
components: ["skill/code", "skill/review"]
evidence: ["bench"]
watches: []
test: "tests/scripts/test_targeted_review_check.py::TargetedReviewCheckTest.test_file_the_base_run_also_creates_is_removed_and_recorded"
queue: "902"
asked: "2026-12-21: the user asked for #902 fixed after the v1.11.0 bench cell hit it"
---

## Change

When a passing targeted test step leaves the tree changed only by new untracked files, the targeted check runs the same command on the base commit (once per base, command and environment, reusing review/base_failure_run.py). If the base run creates every one of those paths, lib/worktree_snapshot.py `remove_created` deletes them, the step's entry goes into the evidence row as `base_artifacts`, and the receipt forms. A file the base run does not create, a tracked change, a timed-out base run or a changed HEAD still refuses with "the command changed the checked tree". Base-failure rows now carry `created`; an old row without it is run again. The tree-change handling of review/full_check_targeted.py sits in its own helper, so the step loop stays under the complexity gate.

## Evidence

bench: a test command that writes a report file into the repo on every run refused the phase receipt on each attempt, though the same command writes the same file on the base commit.

## Result

A test-run artifact the base commit also produces no longer blocks the phase receipt, and the tree left behind matches the receipt.

## Watch

-

## Back-out

Drop the `_judge_created` call in `_tree_change_status` in full_check_targeted.py, `remove_created` and the `created` key of base-failure rows.
