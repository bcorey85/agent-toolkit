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
test: "tests/scripts/test_base_comparison.py::PytestReportCloseTest.test_the_same_failure_on_a_moved_line_passes_and_is_named"
asked: "2026-12-22T19:09:34-06:00: the user said to work through every open non-bench queue item"
unmeasured: "How often a pytest failure on the base stopped a close is not counted."
---

## Change

For a pytest command, `review/base_failure_run.py` runs the command again on a snapshot of the work tree, with a junit report added through `PYTEST_ADDOPTS`, and runs it on the base commit the same way. `lib/failure_report.py` compares the two reports by test name, without line numbers. A test that fails only on the branch makes the close report a failure; one that fails differently, or a run that cannot be compared, waits for a person. A command with a step after its tests, or steps joined by anything but `&&`, is not compared. unittest and Django still read their printed report. A command that itself calls a docker or podman container is not compared, since a base run there could test the checkout. Stored base results from before this change run again.

The base run leaves out a named test file that the base commit lacks, so an old failure beside a new test file is excused and a failure in the new file is named as new. This holds for vitest and jest too. The same test under `FAIL` on one side and `ERROR` on the other is not comparable, no longer a new failure. The phase check judges changed files on a base run of the command as written, so a repo whose own settings write a report file gets no stop from the added flags.

## Evidence

reproduction: a pytest test that failed the same way on the base stopped the close run.

## Result

Such a failure is excused and named, and the close report says when the branch changed the test script or the runner's config.

## Watch

A failure that neither the report nor the text check shows, with the same exit code on both sides, is excused.

A pytest, vitest or jest command that both fails and changes files runs twice on the base. A new test file named only inside a package script is not left out, so that command stays red.

## Back-out

-
