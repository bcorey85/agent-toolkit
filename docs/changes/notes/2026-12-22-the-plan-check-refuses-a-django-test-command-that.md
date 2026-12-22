---
type: "Change"
change_type: "changed"
title: "The plan check refuses a Django test command that finds no tests"
description: "plan_check.py check fails a manage.py test item with no app named that runs outside the manage.py folder, where Django finds 0 tests and exits 0."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T14:57:59-06:00"}
seq: 7
origin: "bench"
kind: "fix"
components: ["script/plan-check"]
evidence: ["r1-T14 WH-200 run"]
watches: []
test: ""
queue: "962"
---

## Change

`plan_check.py` reads each open phase's items with `command_targets.read_django_run` and refuses a run with no label from another folder. The message gives the fix: start with `cd <folder> &&`, or name the apps. An item it cannot read, or one with a top-level directory, is not refused.

## Evidence

r1-T14: the plan's full backend suite item ran 0 tests. Only the close noticed, and the session then ran the whole suite by hand on the branch and the base.

## Result

The bare form is refused and the `cd` form accepted, in a temporary repo.

## Watch

-

## Back-out

-
