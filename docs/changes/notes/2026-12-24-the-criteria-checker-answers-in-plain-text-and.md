---
type: "Change"
change_type: "changed"
title: "The criteria checker answers in plain text and nothing records it"
description: "plan-verifier answers per criterion in plain text, and no script reads or stores the answer."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-24T16:44:02-06:00"}
seq: 10
origin: "user"
kind: "user-rule"
components: ["agent/plan-verifier", "skill/close-branch"]
evidence: ["user-rule", "unproven"]
watches: []
asked: "2026-12-24: make the close of a branch cost less time and money with the same review quality"
unmeasured: "No full close has run on the new text; real runs before and after are still to come."
---

## Change

The answer is one plain-text entry per criterion: met or not met, with file and line. Gone: the JSON form, the row ids, the re-ask about form, `verifier_rows.py`, `verifier_rows_store.py`, `verifier_report.py`, the cleanup refusal on a missing report and the criteria fields of the branch row.

## Evidence

Two real runs: the close was more than half of each run.

## Result

plan-verifier answers per criterion in plain text, and no script reads or stores the answer.

## Watch

Review escapes, naming drift and reflect findings on branches closed this way.

## Back-out

Revert the commit that carries this note.
