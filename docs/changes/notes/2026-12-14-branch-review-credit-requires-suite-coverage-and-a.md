---
type: "Change"
change_type: "fixed"
title: "Branch review credit requires suite coverage and a current criteria verdict"
description: "A setting-skipped close needs green suite evidence. A criteria run cannot write credit from a missing, stale, unfinished or failing verdict."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-14T21:47:52-06:00"}
seq: 4
origin: "session-report"
kind: "fix"
components: ["agent/review-loop"]
evidence: ["census"]
watches: []
test: "tests/scripts/test_review_driver.py::ReviewDriverFailureClassesTest.test_branch_exit_cannot_credit_a_setting_skip_while_ci_is_queued"
asked: "2026-12-14: The user asked to fix #665, including incorrect branch credit and the review label contract. The change does not add a per-function review list."
queue: "665"
---

## Change

Branch exit and criteria runs use the round-cap suite coverage check when the setting skips the full check. The CLI and headless driver check the published verdict against the branch, HEAD and reviewed tree before writing credit. The reviewer list accepts test-intent-reviewer.

## Evidence

The close loop recorded credit with a queued suite and a NEEDS CHANGES verdict. The headless test also expected credit for a missing criterion.

## Result

A CLI replay refused missing, queued and failed runs, a missing verdict, NEEDS CHANGES and a stale pass. A current PASS and green suite recorded credit. Standalone reviews retain their existing receipt policy.

## Watch

-

## Back-out

Revert the credit and verifier changes together.
