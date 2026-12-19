---
type: "Change"
change_type: "fixed"
title: "A split criterion needs a nonblank sign-off on every override"
description: "The plan verifier reports a gap for a blank override even when a signed part comes first."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-19T09:22:25-06:00"}
seq: 1
origin: "session-report"
kind: "fix"
asked: "2026-12-19: After the review identified #803, the user asked to do all the work now yourself. This fixes split-row recording only; the 2026-12-09 decision to keep the verifier on Sonnet stands."
components: ["agent/plan-verifier"]
evidence: ["verifier_rows.py record"]
watches: []
test: "tests/scripts/test_verifier_rows.py::RecordVerbTest.test_record_requires_nonblank_signoff_on_every_split_override"
queue: "803"
---

## Change

Rank a whitespace-only sign-off as missing. Use the same nonblank check when carrying a sign-off to the combined row and deciding whether it is a gap.

## Evidence

Before the change, verifier_rows.py record returned PASS with the signed part first and NEEDS CHANGES with the blank part first on the same split ticket criterion. The CLI regression failed with zero gaps.

## Result

The record command reports NEEDS CHANGES with one gap in both orders and PASS with zero gaps when both parts are signed.

## Watch

-

## Back-out

Revert the verifier sign-off change and its regression case.
