---
type: "Change"
change_type: "changed"
title: "A plan names the steps a new piece shares with the nearest existing one"
description: "Each new unit's Reuse Map line names the nearest existing piece, the steps the two share and the one place where those steps will stand, in place of a reason why nothing covers it."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-27T01:02:40-06:00"}
seq: 1
origin: "bench"
kind: "user-rule"
components: ["skill/architect-core", "agent/architect", "script/plan-check"]
evidence: ["bench run", "user rule"]
watches: []
asked: "2026-12-27: the user said yes to putting the tested paragraph in place of the shipped one, after seeing the counts and what they do not show"
unmeasured: "Measured on plans by an architect bench with the rule on and off, not by the rule meter, which cannot grade a whole plan. Not measured: finished code, any other planning model, and the rule beside the phase rules that came with 2.9.0; the bench ran on 2.8.0."
---

## Change

- In `claude/.claude/skills/architect-core/SKILL.md` a new unit's Reuse Map line no longer says why no listed unit covers it. It names the nearest existing piece, the steps both do, the one home for those steps with the phase that moves them there, and what stays apart. The search and its hit count stay as they were.
- The line is also due for a new query, a new constant and each new helper in the tests.
- Shared steps of more than two lines get one home before the new unit uses them. Steps that would not have to change together stay apart.
- `plan_check.py` checks the search as before. Its message for a missing search shows the new form.

## Evidence

bench run: the architect wrote plans for four tickets of one web app that the rule had not been written for, three plans a side and ticket. Blind readers counted the second copies of existing code that each plan orders, from a key written before the first plan. The bar was fixed before the first plan. user rule: the user asked for near-copies to end without having to look for them by hand.

## Result

Twelve plans a side, on the bench and not on the rule meter:

| | Rule on | Rule off |
| --- | --- | --- |
| Second copies ordered | 10 | 26 |
| Left after the second plan reader | 8 | 20 |
| Copies on the blind judge's own list | 1 | 11 |
| Plans that order at least one copy | 9 of 12 | 12 of 12 |
| Plans with a copy on the judge's own list | 1 of 12 | 9 of 12 |
| Dollars a plan | 3.15 | 2.96 |
| Model minutes a plan | 6.7 | 6.2 |

- An earlier bench of the same text on two other tickets, six plans a side, had 9 copies against 19 and missed its stricter bar of a third. There two plans moved steps to a shared place and gave them a stricter rule, which changed the old caller. None was confirmed here.
- It does not show less harm, or fewer copies in finished code. In the real work on the four tickets, 4 of the 11 copies that the plans ordered reached the code.

## Watch

In the next three real tickets, count the second copies in the finished branch, and read each move of existing code for a changed old caller.

## Back-out

Revert the commit: the paragraph, its row in the rule anchors, and the two form texts in `lib/reuse_searches.py`.
