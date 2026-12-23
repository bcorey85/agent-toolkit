---
type: "Change"
change_type: "fixed"
title: "A commit is recorded when the same call removes its worktree"
description: "branch_facts.py reads a removed worktree's commits through the shared Git directory, where it used to lose both the commit and the failure record."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T20:35:01-06:00"}
seq: 15
origin: "hillclimb"
kind: "fix"
components: ["script/branch-facts"]
evidence: ["transcript read"]
watches: []
test: "tests/scripts/test_branch_facts.py::BranchFactsTest.test_a_commit_is_recorded_when_the_same_call_removes_its_worktree"
---

## Change

The pre hook saves each checkout's shared Git directory. When the checkout is gone after the call, the commit hook records its commits, or its failure, there. A snapshot saved before this change has no such directory and behaves as before.

## Evidence

Seen in one user session of 2026-12-22, read by /hillclimb.

## Result

The new test fails on the old script with the message seen in the session, and passes on the new one.

## Watch

-

## Back-out

Revert this commit.
