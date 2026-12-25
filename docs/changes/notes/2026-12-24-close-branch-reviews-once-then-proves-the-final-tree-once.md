---
type: "Change"
change_type: "changed"
title: "/close-branch reads one frozen tree, fixes in one batch, then checks the final tree once"
description: "The main session drives the close. Code and security review, structure review and the AC check run at the same time; decisions are sorted before any edit; the final tests start only when nothing is open."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T08:10:00-06:00"}
seq: 3
origin: "user"
kind: "user-rule"
components: ["skill/close-branch", "agent/plan-verifier", "agent/code-reviewer", "agent/smell-reviewer", "agent/review-loop"]
evidence: ["user rule", "bench run"]
watches: []
unmeasured: "The full runs of the final text are not scored yet."
asked: "2026-12-24: the user asked for a lighter flow that scores substantially better on ENGINEERING.md, and left the design to the session"
queue: "6"
---

## Change

- `skills/close-branch/SKILL.md`: the main session drives the close. Code and security review, structure review and the criteria check read one frozen tree at the same time. Decisions are sorted before any edit, the fixes are one batch, and the tests, lint and types of the changed parts run once, last.
- Cost and time never narrow a review.
- `agents/plan-verifier.md`: reads what each cited test really opens and looks for a route no test tries. Reports weakened tests.
- `skills/_shared/review-loop.md`: serves `/review`; the close reads only the parts it uses.
- The close no longer sends a separate test reviewer.

## Evidence

One final-checks run a side on a WH-200 branch: both versions recorded an AC as done from tests that open only the detail page, while two other routes leak. In an earlier run the close ran its final tests three times because answers changed the code after them.

## Result

Not measured yet.

## Watch

-

## Back-out

Revert the commit.
