---
type: "Change"
change_type: "changed"
title: "The close keeps only the findings list as its record"
description: "The close ends with the findings and their outcomes, the criteria, the checks and the files cleanup deletes."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-24T16:46:16-06:00"}
seq: 15
origin: "user"
kind: "user-rule"
components: ["skill/close-branch"]
evidence: ["user-rule", "unproven"]
watches: []
asked: "2026-12-24: make the close of a branch cost less time and money with the same review quality"
unmeasured: "No full close has run on the new text; real runs before and after are still to come."
---

## Change

Gone from the close: the branch row (`log_branch_row.py`), the deferred queue read and `deferred_findings.py`, the recap file and its change map, helper search, criteria-change grep, concentration, companion branches and smoke checklist sections. Review finding rows stay, because escape accounting reads them. Lost as a measure: branch cost rows are no longer written, since a push only reruns a row that exists.

## Evidence

Two real runs: the close was more than half of each run.

## Result

The close ends with the findings and their outcomes, the criteria, the checks and the files cleanup deletes.

## Watch

Review escapes, naming drift and reflect findings on branches closed this way.

## Back-out

Revert the commit that carries this note.
