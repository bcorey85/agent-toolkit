---
type: "Change"
change_type: "fixed"
title: "Record plan-verifier outcomes on a later verdict"
description: "When a later verifier report settles a gap, intake sees the outcome on the original finding."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-15T00:09:40-06:00"}
seq: 1
origin: "session-report"
kind: "fix"
components: ["agent/plan-verifier", "skill/close-branch"]
evidence: ["census"]
watches: []
test: "tests/scripts/test_verifier_rows.py::RecordVerbTest.test_done_rerun_appends_a_fixed_outcome_for_the_original_finding"
queue: "687"
---

## Change

The review driver and `verifier_rows.py record` reuse a finding ID only for a unique match to a tracked open finding on the same task and branch. A `done` verdict with evidence appends `fixed`; a signed override appends a rejected ask, not a fix. A repeated gap, omission, ambiguous match or manual check does not close a finding.

## Evidence

census

## Result

In a synthetic `record` run, a partial ticket item followed by a passing report previously left one open finding. The same reports now append the outcome under the original ID. Readers that take the latest row see one fixed finding. Historical findings are not backfilled.

## Watch

-

## Back-out

Revert the verifier recording change. Existing log rows remain intact.
