---
type: "Change"
change_type: "changed"
title: "Split the Automated Verification items out of plan_sections"
description: "The Automated Verification items moved out of plan_sections.py into plan_automated_items.py, with no behavior change."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-22T15:04:18-06:00"}
seq: 7
origin: "session-report"
kind: "fix"
components: ["script/plan-format"]
evidence: ["census"]
watches: []
test: ""
asked: "2026-12-22T15:04:12-06:00: the user said to work through every open non-bench queue item"
queue: "956"
---

## Change

lib/plan_automated_items.py now holds the Automated Verification items: their text and tags, command selection and the gate environment. The plan folder's file names moved to lib/plan_file_names.py. Two patterns or constants with no separate use were removed: MID_EDIT_KINDS and AUTOMATED_ITEM.

## Evidence

lib/plan_sections.py was 809 lines, over the 800 line limit the merge gate applies to a branch that grows a file.

## Result

lib/plan_sections.py is 518 lines and lib/plan_automated_items.py is 264 lines. plan_format re-exports the same names apart from the two removed ones.

## Watch

-

## Back-out

Revert the commit.
