---
type: "Change"
change_type: "fixed"
title: "A resumed phase's passing check counts as its review at the stop"
description: "A /code resume whose ordinary phase has a passing targeted check of the tree can write its stop, and a tick in a git-ignored plan counts as progress."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T23:55:45-06:00"}
seq: 17
origin: "session-report"
kind: "fix"
components: ["skill/code", "script/resume-review-gate"]
evidence: ["issue #995"]
watches: []
test: "tests/scripts/test_fork_write_scope.py::ResumeReviewTest::test_a_passing_phase_check_counts_for_an_ordinary_phase_and_not_for_the_close_pass"
asked: "2026-12-22T23:50:54-06:00: the user approved the stop.md hook accepting a resumed phase's own passing check and a tick in an ignored plan folder, with a branch close still needing its review"
queue: "995"
---

## Change

A resume that changed source lets its stop through when the targeted check of the resumed ordinary phase finished after
the resume and covers the tree. The plan and phase come from the run's phase.json, and a closing phase never counts.

The resume record keeps the plan file's path and digest, so a tick in a git-ignored plan is no longer read as nothing
changed.

Still refused: a resume with no plan, a closing phase, a check with no --plan and --phase or of another phase or base, a
branch-exit or standalone review check, a failed check, and an edit or commit after the check. A plan or phase that
cannot be read or found does not count. A resume that changed nothing still gets the repeat-stop refusal once.

## Evidence

Issue #995, reports 1 and 2.

## Result

Run by hand in scratch repos through the real commands and the Write hook. Allowed: a resumed phase with a source edit
and its check, and a resume whose progress is a tick in an ignored plan. Refused: no check, an edit after the check, a
repeat stop with no tick, a Close pass with a plain check, a Close pass with its own check, and a check of another phase.

## Watch

-

## Back-out

Revert the commit.
