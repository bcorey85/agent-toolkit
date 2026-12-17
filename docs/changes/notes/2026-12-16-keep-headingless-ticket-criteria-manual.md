---
type: "Change"
change_type: "fixed"
title: "Keep headingless ticket criteria manual"
description: "Use the manual-only criteria file when a ticket lacks a criteria heading; do not repeat its manual IDs from verdict rows in the smoke checklist."
generated: {"by": "claude-code/gpt-6.3-astra", "at": "2026-12-16T22:38:05-06:00"}
seq: 3
origin: "user"
kind: "fix"
components: ["script/verifier-rows", "script/plan-criteria"]
evidence: ["procedure run"]
watches: []
test: "tests/scripts/test_verifier_rows.py::RecordVerbTest.test_record_reports_a_missing_item_in_headingless_manual_criteria"
queue: "772"
---

## Change

`claude/.claude/scripts/lib/plan_criteria.py` uses the manual-only criteria file when a ticket lacks a criteria heading. `claude/.claude/scripts/lib/verifier_rows.py` neither repeats those IDs in the smoke checklist nor lets a no-criteria reply skip them. Legacy no-criteria handling elsewhere is unchanged.

## Evidence

Isolated proof /tmp/close-manual-criteria-proof.log resolves the draft /home/brandon/agent-toolkit-close-credit-batch/claude/.claude/scripts/lib/verifier_rows.py and review_driver.py. Eight manual IDs produced eight rows and eight checklist entries. Omitting AC8 still produced eight distinct manual checklist entries and recorded the AC8 gap.

Round-one scoped `test_verifier_rows.py`: before the fix an all-manual headingless reply with `not_applicable: true` returned zero gaps; after it, the same reply recorded the declared ID as missing and reported one gap. The legacy NA cases still passed.

## Result

Manual criteria stay manual, and an omitted verdict cannot disappear from the criteria result.

## Watch

-

## Back-out

Revert this change and its linked procedures together.
