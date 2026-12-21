---
type: "Change"
change_type: "fixed"
title: "Resolve short base shas in loop_credit record-phase"
description: "Resolve abbreviated --base refs in loop_credit.py record-phase instead of failing with no clean review."
generated: {"by": "antigravity/gemini", "at": "2026-12-20T20:53:06-06:00"}
seq: 10
origin: "session-report"
kind: "fix"
components: ["skill/code"]
evidence: ["session-report"]
watches: []
test: "tests/scripts/test_plan_edit.py::PlanEditAndRelayCountsTests::test_record_phase_resolves_short_base_sha"
queue: "875"
---

## Change

Resolved `--base` through `full_check_receipt.resolve_check_base` in `loop_credit.py record-phase` (and `full_check_receipt.record_phase_completion`), returning an explicit unresolvable-base error when `--base` does not resolve to a commit.

## Evidence

Reproduced with a short SHA passed to `loop_credit.py record-phase` and verified in `test_plan_edit.py::PlanEditAndRelayCountsTests::test_record_phase_resolves_short_base_sha`.

## Result

`loop_credit.py record-phase` accepts abbreviated commit SHAs and refs matching the stored targeted-evidence base commit, and reports unresolvable refs clearly.

## Watch

-

## Back-out

Revert the branch commit; `record-phase` returns to raw string matching on `--base`.
