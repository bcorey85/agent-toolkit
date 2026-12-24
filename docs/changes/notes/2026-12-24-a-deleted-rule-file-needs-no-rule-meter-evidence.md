---
type: "Change"
change_type: "fixed"
title: "A deleted rule file needs no rule-meter evidence"
description: "The merge gate's rule-meter check no longer asks for evidence for a rule file the branch deletes."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-24T00:07:34-06:00"}
seq: 1
origin: "user"
kind: "fix"
components: ["script/merge-gate"]
evidence: ["incident"]
watches: []
test: "tests/scripts/test_phase_change_file.py::PhaseChangeFileTest.test_a_deleted_rule_file_needs_no_meter_evidence_but_an_edit_or_add_beside_it_does"
asked: "2026-12-24T06:03:10Z: the user ruled that the merge check that wants meter evidence for a deleted skill is to be fixed. The ruling covers this one check and no other"
queue: "1064"
---

## Change

The merge gate's `rule-meter` check, which `phase_change_file.py --branch` also runs, asks for no evidence for a rule file the branch deletes (agent-evals#1064). An edited or added rule file still needs it, also beside a delete, so a move still needs evidence or an approved move for the added file.

## Evidence

incident: the check asked for on/off counts for a deleted skill. No run can produce counts for text that no longer exists, so an approved delete could not pass.

## Result

The reproducing test is refused before the change on the delete alone. After it the delete passes, and an edited and an added rule file beside it are still refused.

## Watch

-

## Back-out

Revert the change.
