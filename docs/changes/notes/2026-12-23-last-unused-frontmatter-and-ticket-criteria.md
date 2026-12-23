---
type: "Change"
change_type: "removed"
title: "Last unused frontmatter and ticket-criteria helpers are deleted"
description: "The helpers that only tests still called are gone from the frontmatter reader and the ticket-criteria parser."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-23T04:17:28-06:00"}
seq: 3
origin: "session-report"
kind: "fix"
components: ["script/plan-format"]
evidence: ["caller scan"]
watches: []
test: ""
unmeasured: "Dead code: no caller ran it, so no run changes"
queue: "986"
---

## Change

Deleted, with no caller outside tests:

- `lib/script_state_io.py`: `frontmatter_value` and `_frontmatter_key_line`, with the re-export in `lib/script_utils.py`.
- `lib/plan_criteria.py`: `labelled_ticket_criteria`, with the import and `__all__` entry in `lib/plan_format.py`.

`FrontmatterCrlfTest` in `test_script_utils.py` is deleted with its one test: its only subject was `frontmatter_value`.

The two `labelled_ticket_criteria` calls in `test_verifier_rows.py` now go through `PlanFolder.labelled_criteria`. No assertion changed.

## Evidence

A caller scan over the toolkit, `~/dotfiles` and `~/agent-evals` found no shipped caller of these names.

## Result

No behavior changes.

## Watch

-

## Back-out

Revert this branch's merge.
