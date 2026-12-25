---
type: "Change"
change_type: "changed"
title: "The plan reviewer looks for dead code and doubled rules that the plan orders"
description: "The plan reviewer looks for dead code the plan orders and for a rule the plan has written twice. Repaired by those finds, plans led to about half the structure faults in the finished code."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T10:15:20-06:00"}
seq: 9
origin: "bench"
kind: "user-rule"
components: ["agent/plan-reviewer"]
evidence: ["bench run", "user rule"]
watches: []
asked: "2026-12-25: the user asked whether more faults can be caught in the plan before the build, with quality and speed ahead of cost"
unmeasured: "Six builds a side on three apps, under the 32-run floor of an open proof. How many finds a real plan gets, and what the close still finds after them, is not known."
---

## Change

- `agents/plan-reviewer.md` § What you look for has two more kinds of finding, each filed as a GAP.
  - **Dead code the plan orders:** what a phase says to keep, or stops calling, and nothing in the running product uses once the last phase lands.
  - **A rule the plan has written twice:** a query, formula, rule or constant that the plan tells the builder to repeat, match or restate, where a change to one copy would have to be made in the other.
- The clause "something built here that the codebase already does elsewhere" is gone from the kind above them. The second new kind covers it.
- Planning settles these finds by itself, like every other GAP.

## Evidence

bench run: three plans, for tickets on three open-source apps, were repaired by the finds of these two kinds alone. Each repaired plan was built twice by the same builder, beside two builds of the old plan.

user rule: on 2026-12-25 the user put quality and speed before cost, and asked for more to be caught in the plan.

## Result

Structure faults worth a fix before the merge, mean a build, all counted in one blind pass:

| App | Old plan | Repaired plan |
|---|---|---|
| mealie | 4.5 | 1.0 |
| Actual | 2.5 | 1.0 |
| A third app | 6.0 | 4.0 |
| Sum | 13.0 | 6.0 |
| Only the serious ones | 7.0 | 3.0 |

- Every fault that a repair touched is gone (6.5 to 0 a build). All others stay (6.5 to 6.0).
- The hidden tests pass on every build, and no ticket line was lost from a plan. A build costs the same, a repair 1.40 dollars a plan, a review no more than before.
- The laxest reader alone counts 26.5 to 20.0, the same number fewer but only a quarter.
- Two of the three plans are ones the text was written from. The third gains least, and both its new builds follow the clearer plan into one small gap that both old builds had covered.
- The builders were plain Claude with the plan. `/code` and the close were not run after them.
- In an earlier trial on two other plans, 12 true faults worth a fix were named only with the two kinds, and 1 of 17 claims was false. On one of the plans both reviews by the old text named a true blocker of another kind that neither review by the new text named.

## Watch

-

## Back-out

Revert the commit.
