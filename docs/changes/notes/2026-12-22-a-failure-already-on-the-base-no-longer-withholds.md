---
type: "Change"
change_type: "changed"
title: "A failure already on the base no longer withholds review credit"
description: "The whole check and review credit compare each failed test with the base, in every kind of repo."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-22T21:49:40-06:00"}
seq: 13
origin: "user"
kind: "fix"
components: ["skill/close-branch", "shared/review-loop"]
evidence: ["reproduction"]
watches: []
test: "tests/scripts/test_base_comparison.py::WholeCheckCreditTest.test_review_credit_requires_the_same_failure_not_just_the_same_test_on_base"
asked: "2026-12-22T19:37:44-06:00: the user approved that branch credit may excuse a test that already failed the same way on the base, in every kind of repo"
unmeasured: "How often a failure on the base withheld review credit is not counted."
---

## Change

A failed whole check is judged by the same per-test comparison as the phase check and the close. A joined check runs only its failed parts again, each on its own command. The full-check receipt keeps the failed tests of each excused part with their hashes, and the credit command checks them against the stored base results without running anything. The older proof that compared whole unittest reports, and the discovery scope reader it used, are removed. A receipt in the older shape earns no credit.

No test is deleted. `test_review_credit_requires_the_same_failure_not_just_the_same_test_on_base` moves from `test_full_check_receipt.py` to `test_base_comparison.py`. Its second half now changes `app.py` instead of running `python3 -O`, because the base now runs under the same interpreter. Two expectations in `test_full_check.py` gain the line that says nothing was compared.

## Evidence

reproduction: a failure already on the base earned review credit only in a flat unittest checkout whose change lay outside test discovery.

## Result

The check still reports `failed (exit 1)` and names each excused test, and credit can then be recorded. A part that runs no test, such as lint, keeps the whole check unexcused. With no `--base` the check says that nothing was compared.

## Watch

A new break after an assertion that already fails on the base, in the same test, stays hidden from branch credit too.

## Back-out

-
