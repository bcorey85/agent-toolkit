---
type: "Change"
change_type: "fixed"
title: "Targeted check matches base failures that differ only in random values"
description: "The targeted check and the full check treat unittest failures that differ only in UUIDs or object addresses as the same failure."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-21T23:50:44-06:00"}
seq: 14
origin: "session-report"
kind: "fix"
components: ["script/full-check", "script/check-output"]
evidence: ["incident"]
watches: []
test: "tests/scripts/test_targeted_review_check.py::PutBackTest.test_a_failure_that_differs_from_the_base_only_in_random_values_is_excused"
queue: "935"
---

## Change

UUIDs and `at 0x<hex>` addresses are masked before the text of a unittest failure is hashed, so a failure that differs from the base run only in these matches it. Block headers, which are the comparison keys, are not masked.

A stored base row without the `masked` mark is not reused, so the base command runs once more for each stored key. The full check masks the same values in its failure signature; a stored receipt that holds a UUID or address stops matching until the full check runs again on the base.

## Evidence

incident: a test failed on both sides with a random UUID in its message, and `plan_edit.py tick` refused the phase; a second session hit it the same day.

## Result

The reproducing test is refused before the change and excused after it. A different non-random value in the same test is still refused.

## Watch

-

## Back-out

Revert the change; stored base rows need no cleanup.
