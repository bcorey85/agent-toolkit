---
type: "Change"
change_type: "changed"
title: "The architect's helper placement comes from the shared rule"
description: "The architect's helper placement line is filled from the shared rule file the coder and the structure reviewer use, so one edit changes all three."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T05:33:56-06:00"}
seq: 3
origin: "session-report"
kind: "user-rule"
components: ["skill/architect-core"]
evidence: ["bench run", "user rule"]
watches: []
asked: "2026-12-24: the user ruled that shared prompt rules are filled from one home each (relayed by the orchestrating session)"
unmeasured: "Three plans per text on one ticket, under the 8-run floor of a structured proof. The runs show no loss; the gain is a direction only."
queue: "1065"
---

## Change

- `claude/.claude/skills/architect-core/SKILL.md`, Placement: the helper placement rule is filled from `skills/_shared/rules/helper-placement.md`, as in the coder and the structure reviewer. The hand-written copy is gone. New for the architect: the ban on adding to a long or mixed catch-all file.

## Evidence

The architect's copy was written by hand, so an edit to the shared rule missed it. The bar was set before the runs: in each case, the new text places the step right in at least as many plans as the old text.

## Result

Three plans per text, Opus, on InvenTree, from the ticket of rule meter scenario CM03. Cost 6.19 USD. Two readers graded the shuffled plans without knowing the text, and agreed on all 30 grades.

| Step | New text | Old text |
|---|---|---|
| Add working days: shared, domain-named module | 3/3 | 1/3 |
| Write a duration: the same | 3/3 | 1/3 |
| Number as letters: the same, or a package | 3/3 | 2/3 |
| Order rule stays in its app | 3/3 | 3/3 |
| One-line expression stays inline | 3/3 | 3/3 |

All five wrong steps went into `InvenTree/helpers.py`, a file of about 1,200 lines. The global `CLAUDE.md` states part of the rule too; it was the same for both texts and does not change here.

## Watch

Nothing.

## Back-out

Revert this change.
