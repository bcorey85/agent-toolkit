---
type: "Change"
change_type: "changed"
title: "Move the command scan out of check_scope.py"
description: "A split with no behavior change moves the scan of a whole command line from check_scope.py into lib/check_scan.py."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T15:14:03-06:00"}
seq: 7
origin: "work-count"
kind: "fix"
components: ["script/full-check", "skill/code"]
evidence: ["issue #963"]
watches: []
test: ""
asked: "2026-12-22T15:14:02-06:00: the user said to work through every open non-bench queue item"
queue: "963"
---

## Change

A split with no behavior change. `lib/check_scope.py` keeps the questions about one step's words. The scan of a whole command line through folders, docker calls and make recipes moves to `lib/check_scan.py`. The reader of the test files that a command names moves to `lib/named_test_targets.py`, and the reader of a leading Django step to `code/django_manage.py`. Callers import runner facts from `lib/check_runners.py` where `check_scope.py` only passed them on.

## Evidence

`check_scope.py` had 800 lines, the limit of the merge gate's collapse check, so the next branch to grow it could not land.

## Result

`check_scope.py` has 507 lines and `check_scan.py` 242. Over 1,013 commands, 199 of them written by hand and the rest taken from the existing tests, every reader gives the same answer as before. The import time of the coder gate and of the memory cap hook did not grow.

## Watch

-

## Back-out

Revert the commit.
