---
type: "Change"
change_type: "changed"
title: "The planning word budget no longer counts the eng-spec scripts folder"
description: "The planning word budget stops counting skills/eng-spec/scripts/ and keeps its ceiling of 8,700."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-23T21:28:42-06:00"}
seq: 13
origin: "session-report"
kind: "user-rule"
components: ["script/spec-budget-gate"]
evidence: ["user rule"]
watches: []
test: "tests/scripts/test_spec_budget_gate.py::SpecBudgetGateTest.test_templates_scripts_and_unrelated_files_do_not_count_toward_total"
asked: "2026-12-23: the user ruled that the planning word budget stops counting the eng-spec scripts folder and keeps its ceiling"
unmeasured: "A gate's counted file set is not a prompt rule the rule meter can grade; the user ruled on the behavior itself."
queue: "1048"
---

## Change

The user ruled on 2026-12-23 that the planning word budget stops counting `skills/eng-spec/scripts/`, and was told that this loosens a guard. The ceiling is unchanged at 8,700. An edit to a file in that folder is not gated, and its words are left out of the total. Every prompt file stays counted.

## Evidence

user rule

## Result

Master's tree counted 8,729 words before and 7,763 after, against 8,700. An edit that takes the prompt files over 8,700 is still refused.

## Watch

-

## Back-out

Revert this change. The scripts folder is counted again, which puts the tree over its ceiling.
