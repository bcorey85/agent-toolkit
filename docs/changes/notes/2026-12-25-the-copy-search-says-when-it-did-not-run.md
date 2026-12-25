---
type: "Change"
change_type: "fixed"
title: "The copy search says when it did not run"
description: "branch-prep and audit-prep say that no copy search ran when jscpd wrote no report, with its error line."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T01:35:15-06:00"}
seq: 2
origin: "bench"
kind: "fix"
components: ["skill/refactor"]
evidence: ["real run"]
watches: []
test: "tests/scripts/test_clone_pairs.py::RunJscpdTest.test_a_detector_that_writes_no_report_gives_the_not_run_note"
---

## Change

`skills/refactor/scripts/clone_pairs.py`: when jscpd leaves no report file, the note is "the clone search did not run, jscpd wrote no report" with its first error line. Before, it said that the output did not parse. A report that is there but misshapen keeps the old note.

## Evidence

real run: npx with no network exits 1, the same code jscpd uses for "copies found". In four of four closes without a network, nobody saw that no search had run.

## Result

With a stand-in that prints an npm error and exits 1, branch-prep prints the error line.

## Watch

-

## Back-out

Revert the commit.
