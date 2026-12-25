---
type: "Change"
change_type: "changed"
title: "Each behavior the plan states gets one test"
description: "The builder writes one test for each behavior the plan states, also when the plan lists no test for it. Any other test still needs a failure that is reached in normal use, likely and costly."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T23:55:00-06:00"}
seq: 34
origin: "user"
kind: "user-rule"
asked: "2026-12-24: one test for each behavior the plan describes; the old bar stays for a failure the plan does not mention. The same day they accepted that this wording ships in 2.0.0 unproven"
components: ["skill/coder-core", "agent/test-reviewer", "agent/plan-verifier", "agent/spec-criteria", "shared/plan-format", "skill/close-branch"]
evidence: ["user rule", "controlled replay"]
watches: []
unmeasured: "The round tested a page that said 'none for anything else'. This wording keeps the old bar for other failures and has not been run."
---

## Change

- `skills/coder-core/SKILL.md`, Tests are yours: one test for each behavior the plan states. The bar for any other failure and the two async tests stay.
- `skills/_shared/reviewer/packs/test.md`: a missing test for a stated behavior is a `fix` whatever its failure costs. The old bar holds for any other behavior. A plan line, like an acceptance criterion, keeps a test from being a cull by its shape.
- `agents/plan-verifier.md`: an acceptance criterion from outside the ticket needs its test when it states a behavior the plan describes. Otherwise the old bar holds, with the verdict `bar-exempt`.
- `skills/close-branch/SKILL.md`: the code reviewer also names each stated behavior without a test, and such a gap is not deferred.
- `skills/_shared/plan-format.md`, `agents/spec-criteria.md`: no longer say that a stated behavior gets no test. Which tests a plan lists is unchanged.

## Evidence

The user ruled it for the test branch, and later the same day for 2.0.0. In two phases on two apps, builds with a page that asked for these tests had 1 serious missing test on one app against 7.

## Result

Not measured in this wording.

## Watch

-

## Back-out

Revert the commit.
