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
test: ""
queue: "772"
---

## Change

Use the manual-only criteria file when a ticket lacks a criteria heading; do not repeat its manual IDs from verdict rows in the smoke checklist.

## Evidence

Isolated proof /tmp/close-manual-criteria-proof.log resolves the draft /home/brandon/agent-toolkit-close-credit-batch/claude/.claude/scripts/lib/verifier_rows.py and review_driver.py. Eight manual IDs produced eight rows and eight checklist entries. Omitting AC8 still produced eight distinct manual checklist entries and recorded the AC8 gap.

## Result

Manual criteria stay manual, and an omitted verdict cannot disappear from the criteria result.

## Watch

-

## Back-out

Revert this change and its linked procedures together.
