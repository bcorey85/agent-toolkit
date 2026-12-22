---
type: "Change"
change_type: "fixed"
title: "A CI job that got no GitHub machine is not a failed test"
description: "A CI job that got no GitHub machine no longer pauses merges or reverts a merge."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-22T11:17:02-06:00"}
seq: 3
origin: "session-report"
kind: "fix"
components: ["script/github-run", "script/merge-gate-revert"]
evidence: ["census"]
watches: []
test: "tests/scripts/test_merge_gate_revert.py::MergeGateRevertTest.test_watch_job_without_a_machine_pauses_and_reverts_nothing"
queue: "959"
---

## Change

When the second attempt of the merged commit's run failed only because a job got no GitHub machine, the watch now
ends inconclusive and names the job and the run URL. A branch landing still refuses such a run and names the job.
Any other failure, and jobs that cannot be read, count as red as before.

## Evidence

Run 51100378416 ended as failure on attempts 1 and 2: the macOS job was cancelled with no steps and the summary job
failed because of it. Attempt 3 passed on the same commit.

Read against 27 failed attempts on GitHub, the rule named a job in 16. In each, GitHub gives that job runner id 0 and
the error that no hosted runner acquired it. The other 11 still count as red.

## Result

A missing machine is no longer read as a failed test.

## Watch

-

## Back-out

-
