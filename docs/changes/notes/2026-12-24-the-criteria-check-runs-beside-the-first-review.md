---
type: "Change"
change_type: "changed"
title: "The criteria check runs beside the first review"
description: "plan-verifier starts with the first review and the same one rechecks only what was open or changed; existing tests can prove that something still works."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T19:20:00-06:00"}
seq: 25
origin: "work-count"
kind: "user-rule"
asked: "2026-12-24: the user accepted that 2.0.0 ships this change without proof, and that work on the flow goes on after it"
components: ["skill/close-branch", "agent/plan-verifier", "shared/ac-proof", "shared/plan-format", "agent/test-reviewer"]
evidence: ["user rule", "work log"]
watches: []
unmeasured: "No close has run with the new text yet."
---

## Change

- `skills/close-branch/SKILL.md`: plan-verifier goes out in Step 2 on the same frozen tree, so its gaps go into the first batch of fixes. In Step 5 the same agent rechecks what was open or changed. What only a person can check is listed as open.
- `agents/plan-verifier.md`: it verdicts again only what a recheck names, and runs the Manual Verification items there, because they write to the plan. Repeated lines are gone.
- `_shared/ac-proof.md`: each part of a criterion is judged on its own, so a part that a test can check never goes to a person. For "this keeps working as before", named existing tests, or code that shows the change cannot reach it, are proof. `_shared/plan-format.md` and the test-reviewer's pack follow it.

## Evidence

- In one costed run on Actual, criteria gaps that were found after the last review, and testable parts left to a person, led to a late turn of 3.72 USD and 18 minutes. The same checker's recheck of three criteria cost 0.16 USD, a new check 0.65 USD.
- Two blind judges called several hundred lines of new tests for untouched code a cost to the reader.

## Result

The saving is not measured. No criterion is dropped or reworded.

## Watch

-

## Back-out

Revert the commit.
