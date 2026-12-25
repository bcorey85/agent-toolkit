---
type: "Change"
change_type: "fixed"
title: "The snapshot script prints the tree id without quotation marks"
description: "worktree_snapshot.py prints the bare tree id, as the close's text says, so a shell can compare it and git can read it."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T11:34:09-06:00"}
seq: 14
origin: "session-report"
kind: "fix"
components: ["script/worktree-snapshot", "skill/close-branch"]
evidence: ["real run"]
watches: []
test: ""
---

## Change

`lib/worktree_snapshot.py`, run as a command, printed the tree id as a JSON string, with quotation marks. `/close-branch` keeps that output as its tree ids and gives them to `git diff`. It now prints the bare id. `log-review-finding`, the only script that read the output, no longer takes the marks off.

## Evidence

real run: a close of a finished build on 2026-12-25 kept the output in a shell variable. The comparison with the saved id failed, and `git diff` refused the id with the marks. The session had to repeat the step.

## Result

The output is a tree id that `git cat-file -t` calls a tree. The tests of the script and of `log-review-finding` pass. No new test: the fault cost one repeated step and no wrong record.

## Watch

-

## Back-out

Print the id through `json.dumps` again, and read it with `jq -er .` in `log-review-finding`.
