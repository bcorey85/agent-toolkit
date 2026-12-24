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
asked: "2026-12-24T09:28:00-06:00: the user ruled that #1015 may land with AC14 not shown, and despite the HOLD on agent/plan-verifier from finding 2026-12-24-the-thin-close-settles-more-acs-on-a-real-branch and the HOLD on agent/spec-criteria from finding 2026-10-09-critrun-dropped-at-smoke (relayed by the orchestrating session)"
unmeasured: "Nothing tested the new text of test-reviewer, spec-criteria, plan-format, closing-phases, packs/test.md and 6-finalize.md. The no-test, testable-promise and human-evidence rules in plan-verifier have no measured lift. No rule-meter run: the lane may not run a paid meter."
queue: "1015"
---

## Change

The plan-verifier settles an AC that no test can apply to, such as a README typo, by reading the code. Its evidence starts `no test applies: <reason>`. The review loop passes these rows on, and the close recap lists each one with its reason. The file type never decides it. Each testable ticket promise, one in a comment or under `Manual only` included, is missing unless an executed test would fail if it broke. An AC that only a person can check needs the captured evidence of that check. A passing lint or type check is no test. The test-reviewer, plan-format, closing-phases, spec-criteria and the /eng-spec coverage sweep say the same.

The rule files are `claude/.claude/agents/plan-verifier.md`, `claude/.claude/agents/test-reviewer.md`, `claude/.claude/agents/spec-criteria.md`, `claude/.claude/skills/_shared/plan-format.md`, `claude/.claude/skills/_shared/closing-phases.md`, `claude/.claude/skills/_shared/reviewer/packs/test.md`, `claude/.claude/skills/eng-spec/phases/6-finalize.md`.

`full_check.py` prints `passed (lint only; no test result)` when the check exits 0, the full suite does not run in CI, and every step is a known linter, type checker or format check, named directly or through a known launcher, with known options only. An unknown option (`--exit-zero`, `--help`), a script, or a make or npm target stays unverified. `round_cap_coverage.py` accepts the lint-only result.

## Evidence

The user approved this part of the closing change on issue #1015 on 2026-12-23. In a scratch repo with `Quality check: ruff check .` and no CI, the check printed `unverified (exit 0, no test result shown)`, which stops the close, and the round cap refused the credit.

## Result

A branch in such a repo can close on its check. A test command that ran no test, and a command that does not say what it ran, still read as unverified.

## Watch

-

## Back-out

Revert the commit.
