---
type: "Change"
change_type: "changed"
title: "Targeted check puts back changes the base also makes"
description: "The targeted check puts back tracked files a suite deletes or changes the same way on the base commit."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-21T21:13:47-06:00"}
seq: 8
origin: "user"
kind: "fix"
components: ["script/coder-gate"]
evidence: ["census"]
watches: []
test: "tests/scripts/test_targeted_review_check.py::PutBackTest.test_a_tracked_file_the_base_suite_also_deletes_is_put_back"
queue: "915"
---

## Change

A tracked file that a command deletes or changes, the same way the command does on the base commit, is put back and no longer voids the phase. A file that was already edited comes back only from a copy saved before the command, under `full-check/edit-backup/` of the git dir. A recorded failing run is reused when every failure is on the base commit.

## Evidence

census

## Result

Not measured yet.

## Watch

-

## Back-out

Revert the change; a kept edit copy under the git dir is restored by hand.
