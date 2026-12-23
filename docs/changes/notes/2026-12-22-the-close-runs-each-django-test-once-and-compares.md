---
type: "Change"
change_type: "changed"
title: "The close runs each Django test once and compares only failed tests first"
description: "manage.py test commands with one setup share one run at the close, each counted only when its own tests show in that run's output; a failure reruns the failed tests on both sides before the whole command runs on the base; a file deleted before a command and written by it no longer stops the close."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T14:48:31-06:00"}
seq: 5
origin: "user"
kind: "fix"
components: ["skill/close-branch", "shared/review-loop", "script/criteria-dry-run"]
evidence: ["r1-T14 WH-200 run"]
watches: []
test: "tests/scripts/test_close_commands.py::test_a_label_for_an_absent_class_is_not_proven_by_a_wider_command"
asked: "2026-12-22T14:26:18-06:00: after the r1-T14 timing, the user asked why the hours of repeated test runs are still not fixed"
unmeasured: "Minutes saved on a whole close are not timed yet."
queue: "962"
---

## Change

`lib/command_cover.py` groups the owed `manage.py test` commands that differ only in labels into one run that holds every label. The run executes with `-v 2`, its result row stores the labels that had a test, and `close_proof.command_status` lets a command stand on the run only when one of its labels is recorded. A run that could not finish here, or was left to CI, proves nothing for the others. `close_commands.py` compares only the failed tests with the base first; the whole command runs there only when that does not settle it. `step_changes.put_back` removes a path that was already deleted before the command wrote it, where it refused before and voided the finished results.

## Evidence

r1-T14 ran 17 owed commands one by one: about 56 minutes, 11 of them twice after the false stop, and two whole-command base runs of 604 s and 407 s.

## Result

Read on that plan, 17 commands become 3 runs. An independent review reproduced three false covers in the first version, which judged by folder layout; the run's own output replaced it.

## Watch

-

## Back-out

-
