---
type: "Change"
change_type: "fixed"
title: "An AC that no test can check and a lint-only check can close"
description: "An AC that no test can apply to is settled from the code with a one-line reason, and a lint-only check in a repo with no CI passes as itself, at the round cap too."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-23T14:37:26-06:00"}
seq: 7
origin: "user"
kind: "fix"
components: ["agent/plan-verifier", "agent/test-reviewer", "script/full-check"]
evidence: ["user-rule", "unproven"]
watches: []
unmeasured: "No rule-meter run: the no-test grade in plan-verifier and the matching exception in test-reviewer are new prompt rules with no measured lift. The lane may not run a paid meter."
queue: "1015"
---

## Change

The plan-verifier has a new `no-test` grade: an AC that no test can apply to, such as a README typo, is settled by reading the code, with the `file:line` and one line on why. The test-reviewer files no gap for such an AC and gives the same reason. The file type never decides it. An AC that a test can check still needs a test, new or already there, and one that only a person can check still needs manual evidence. A passing lint or type check is no test.

`full_check.py` prints `passed (lint only; no test result)` when every step of the repo's check is a named lint, type or format check, the check exits 0, and the full suite does not run in CI. `round_cap_coverage.py` accepts that result.

## Evidence

The user approved this part of the closing change on issue #1015 on 2026-12-23. In a scratch repo with `Quality check: ruff check .` and no CI, the check printed `unverified (exit 0, no test result shown)`, which stops the close, and the round cap refused the credit.

## Result

A branch in such a repo can close on its check. A test command that ran no test, and a command that does not say what it ran, still read as unverified.

## Watch

-

## Back-out

Revert the commit.
