---
type: "Change"
change_type: "changed"
title: "A pytest failure that is already on the base no longer stops the close"
description: "The close run and the phase check compare pytest failures test by test with the base, from a report the command writes on a copy of the branch."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-22T19:09:34-06:00"}
seq: 11
origin: "user"
kind: "fix"
components: ["skill/close-branch", "shared/review-loop"]
evidence: ["reproduction"]
watches: []
test: "tests/scripts/test_base_comparison.py::PytestReportWholeCheckTest.test_the_same_failure_on_a_moved_line_is_excused_and_named"
asked: "2026-12-22T19:09:34-06:00: the user said to work through every open non-bench queue item"
unmeasured: "How often a pytest failure on the base stopped a close is not counted."
---

## Change

For a pytest command, `review/base_failure_run.py` runs the command again on a snapshot of the work tree, with a junit report added through `PYTEST_ADDOPTS`, and runs it on the base commit the same way. `lib/failure_report.py` compares the two reports by test name, without line numbers. A test that fails only on the branch makes the close report a failure; one that fails differently, or a run that cannot be compared, waits for a person. A command with a step after its tests, or steps joined by anything but `&&`, is not compared. unittest and Django still read their printed report. A command that itself calls a docker or podman container is not compared, since a base run there could test the checkout. Stored base results from before this change run again.

The run on the snapshot gets a copy of the checkout's ignored files, so a test that needs one fails there as it failed here. Installed packages, environment folders and the folders the command names are linked, and caches are left out. The base run gets no copy at first. When it would excuse the failure and the checkout has ignored files, the command runs on the base once more with the copy, and the failure is excused only when that run fails the same way too, exit code included. This holds for unittest and Django as well. The second run's result is stored and reused until an ignored file's path, size or modification time changes. It costs one more base run, again after each such change, including a change the tests themselves make. Over 1 GB of ignored files, nothing is copied and nothing is compared; the close's rerun of failed tests has the same limit.

A report run that reports a missing file or module that the first run did not is not compared. The close also leaves a unittest or Django failure open when the branch's rerun of the failed tests skipped one of them.

The base run leaves out a named test file that the base commit lacks, so an old failure beside a new test file is excused and a failure in the new file is named as new. This holds for vitest and jest too. The same test under `FAIL` on one side and `ERROR` on the other is not comparable, no longer a new failure. The phase check judges changed files on a base run of the command as written, so a repo whose own settings write a report file gets no stop from the added flags.

## Evidence

reproduction: a pytest test that failed the same way on the base stopped the close run.

## Result

Such a failure is excused and named, and the close report says when the branch changed the test script or the runner's config.

## Watch

A failure that neither the report nor the text check shows, with the same exit code on both sides, is excused.

A run can write to an ignored folder that the command names, since it is linked.

A test that needs `../<other-repo>` finds nothing in a worktree. It is caught only by its missing-file message: one that just searches the folder and finds nothing can fail alike on both sides and be excused.

A pytest, vitest or jest command that both fails and changes files runs twice on the base. A new test file named only inside a package script is not left out, so that command stays red.

## Back-out

-
