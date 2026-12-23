---
type: "Change"
change_type: "fixed"
title: "The checked tree no longer changes by itself after a quick edit"
description: "The work tree fingerprint no longer misses a same-size edit made in the same second as a commit."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T18:13:13-06:00"}
seq: 9
origin: "session-report"
kind: "fix"
components: ["script/close-commands"]
evidence: ["reproduction"]
watches: []
test: "tests/scripts/test_base_comparison.py::GuardedBaseRunTest.test_a_close_failure_is_refused_when_the_branch_changed_the_lockfile"
asked: "2026-12-22T18:12:48-06:00: the user said to work through every open non-bench queue item"
queue: "776"
---

## Change

`lib/worktree_snapshot.py` `work_tree_tree` copies the index with its timestamp.

## Evidence

A close run stopped with "changed the checked tree or HEAD" on a command that changed nothing: once on GitHub, and in 3 of 12 local runs of `tests/scripts/test_base_comparison.py`. The copied index was newer than the real one, so git took a same-size edit made in the same second as the commit for unchanged.

## Result

The same test passed 40 times out of 40. No new test: the lockfile case of `test_base_comparison.py` makes such an edit.

## Watch

-

## Back-out

-
