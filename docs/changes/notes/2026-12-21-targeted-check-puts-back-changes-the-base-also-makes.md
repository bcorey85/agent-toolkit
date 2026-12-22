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
asked: "2026-12-21: the user asked for the test checks that keep rerunning (#915) to be fixed before morning"
---

## Change

A tracked file that a command deletes or changes, the same way the command does on the base commit, is put back and no longer voids the phase. A file that was already edited comes back only from a copy saved before the command, under `full-check/edit-backup/` of the git dir. A recorded failing run is reused when every failure is on the base commit.

The pre-commit step still puts back what differs after it, and cannot tell a hook's change from an edit made while it ran. So it first copies each such file as it stands to `full-check/edit-backup/`, prints that folder with the file names, and the check does not count toward the phase. When a file cannot be copied, nothing is put back, the file is named and the check exits 1.

## Evidence

census

## Result

Not measured yet.

## Watch

-

## Back-out

Revert the change; a kept edit copy under the git dir is restored by hand.
