---
type: "Change"
change_type: "fixed"
title: "A sweep failure from a removed checkout names that checkout"
description: "A branch row no longer reports a hook failure that came from another, deleted checkout."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T23:17:34-06:00"}
seq: 16
origin: "session-report"
kind: "fix"
components: ["script/branch-facts"]
evidence: ["session report"]
watches: []
test: "tests/scripts/test_log_branch_row.py::LogBranchRowTest.test_a_sweep_failure_of_a_removed_detached_worktree_is_not_attributed"
queue: "997"
---

## Change

`telemetry/branch_facts.py` writes the folder the session ran in as `checkout` when that folder's work tree is gone. Before, it wrote `checkout: null`, and `log_branch_row.py` charged the line to every branch whose facts covered that time. When a parent folder still belongs to a work tree, that work tree is named, so a deleted subfolder of a live checkout still counts against its own branch.

## Evidence

The agent-evals failure log held 162 sweep lines "no local branch contains HEAD" with a null checkout. They come from one ended session with an unrecorded turn in a detached checkout that was deleted later (`dev/evals/917/scorer/seal`). Every session start retries that turn, fails and adds a line.

## Result

The new test fails on the old code and passes on the new. Lines already in the log keep `checkout: null`. With no branch either, they name no culprit, and `log_branch_row.py` no longer charges them to any branch. The retry at each session start is unchanged.

The missing session transcript in the same issue was already fixed on 2026-12-21 (46391e39, #888). All 11 stored cases had offset 0 and nothing pending, so the session never wrote a transcript and no fact was lost. A transcript lost with turns pending is still reported.

## Watch

-

## Back-out

-
