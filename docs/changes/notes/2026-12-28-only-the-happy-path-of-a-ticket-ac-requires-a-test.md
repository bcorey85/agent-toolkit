---
type: "Change"
change_type: "changed"
title: "Only the happy path of a ticket AC requires a test"
description: "Only a ticket AC requires a test: one, for its happy path. A behavior or criterion that the plan adds requires none, and no reviewer may ask for one."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-28T08:34:23-06:00"}
seq: 22
origin: "user"
kind: "user-rule"
components: ["skill/coder-core", "agent/test-reviewer", "agent/plan-verifier", "agent/spec-criteria", "shared/plan-format", "shared/review-loop", "skill/close-branch"]
evidence: ["user rule", "code read"]
watches: []
asked: "2026-12-28: require tests only for the happy path of ticket ACs, never for criteria the plan makes up"
unmeasured: "No build has run with this wording. The next builds show whether the test count falls and whether a serious defect ships that a test would have caught."
---

## Change

- `skills/_shared/rules/required-tests.md` is new and the one home of the rule. The build script fills it into `skills/coder-core/SKILL.md`, `skills/_shared/plan-format.md` and the test reviewer's pack.
- Any other test is optional, and only for a failure that is reached in normal use, likely and costly.
- `skills/_shared/plan-format.md`: a plan lists the required tests and no others.
- `skills/coder-core/SKILL.md`: the two async tests are no longer asked for each time. What each control does during a request is still decided. "Test one input per branch" is gone.
- `agents/test-reviewer.md`: a missing test is a finding only for a ticket AC's happy path. The promise walk covers the ticket's ACs, not the plan's lines. An added test that proves no ticket AC and misses the bar is a cull, also when the plan names its case.
- `agents/plan-verifier.md`, `skills/_shared/ac-proof.md`, `agents/spec-criteria.md`, `skills/close-branch/SKILL.md`, `skills/_shared/review-loop.md`: say the same. A case that no test opens is settled by reading the code.
- It replaces the rule of 2026-12-24, one test for each behavior the plan states.

## Evidence

The user ruled it. In two finished builds, a plan listed the tests for many edge cases of its own: 57 added tests for 22 criteria on one app.

The case against it: a cap on the tests that a plan may list once made a build catch 10 fewer of 33 planted bugs. This rule keeps tests for likely, costly failures, but nobody asks for a missing one.

## Result

Not measured.

## Watch

Nothing.

## Back-out

Revert the commit.
