---
type: "Change"
change_type: "fixed"
title: "Fix churn resets at a Collapse commit"
description: "fix_churn resets a file's fix count at a Collapse commit, not only at a collapse/ merge."
generated: {"by": "claude-code/claude-sonnet-5-5", "at": "2026-12-19T21:03:05-06:00"}
seq: 1
origin: "session-report"
kind: "fix"
components: ["script/fix-churn"]
evidence: ["census"]
watches: []
test: "tests/scripts/test_fix_churn.py::CollapseCommitResetTest.test_collapse_commit_resets_the_count_to_the_fixes_after_it"
queue: "832"
---

## Change

A non-merge commit whose subject starts with Collapse resets the fix count of each file it touches and each file path its subject names. An empty `Collapse <path>: ...` commit records a no-change collapse. The collapse/ merge signal stays.

## Evidence

agent-evals #650 landed as single-parent commit 293c6d05 and bin/build_changes.py kept 10 fix commits; after the change fix_commit_counts gives it none.

## Result

bin/build_changes.py in agent-evals: 10 fixes before, none after. bin/tao_scoreboard.py stays at 5 until an empty Collapse commit is made.

## Watch

Any Collapse commit that names a file resets it, even one that is not a real collapse.

## Back-out

Revert the commit; the collapse/ merge reset is unchanged.
