---
type: "Change"
change_type: "changed"
title: "Move the whole-suite reader into lib/whole_suite_steps.py"
description: "A split with no behavior change moves the reader that says whether a verification command runs a whole test suite into lib/whole_suite_steps.py."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-22T14:17:43-06:00"}
seq: 6
origin: "session-report"
kind: "fix"
components: ["script/full-check", "skill/code"]
evidence: ["issue #944"]
watches: []
test: ""
---

## Change

A split with no behavior change. The whole-suite reader, including its reading of package.json script bodies, moves out of `lib/memory_cap_scope.py`, `lib/check_scope.py` and `lib/launched_command.py` into `lib/whole_suite_steps.py`. The command scan in `check_scope.py` takes a judge from its caller and imports nothing from the new module. The one visible difference is the warning for an unreadable package script, which now starts with the new module name.

## Evidence

The merge gate collapse check refuses a branch that grows a file past 800 lines, and the fix for issue #944 grew two such files.

## Result

`check_scope.py` has 800 lines and `launched_command.py` 799. The 38 test files that cover the touched modules pass (944 tests), and lint passes on the changed files.

## Watch

-

## Back-out

Revert the commit.
