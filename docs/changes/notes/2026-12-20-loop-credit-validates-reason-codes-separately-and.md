---
type: "Change"
change_type: "fixed"
title: "loop_credit validates reason codes separately and emits parseable multi-reviewer credit commands"
description: "loop_credit.py record-phase distinguishes invalid --reason values from missing targeted evidence using CREDITED_REASONS, and loop_credit.py record emits a shlex-joined credit_command with separate reviewer arguments."
generated: {"by": "antigravity/gemini-neon-medium", "at": "2026-12-20T23:59:55-06:00"}
seq: 13
origin: "session-report"
kind: "fix"
components: ["script/loop-credit", "skill/review-loop"]
evidence: ["session report"]
watches: []
test: "tests/scripts/test_plan_edit.py::PlanEditAndRelayCountsTests.test_record_phase_distinguishes_invalid_reason_from_missing_evidence"
queue: "878"
---

## Change

`loop_credit.py record-phase` checks `--reason` against `CREDITED_REASONS` before recording phase completion and reports the accepted codes on mismatch instead of the missing-evidence message. `loop_credit.py record` and `ci_handoff` share `record_command`, which builds a `shlex.join`-ed invocation with separate `--reviewers` tokens, and `record` prints `credit_command` in its JSON output. `skills/_shared/review-loop.md` names the accepted reason codes and takes `credit_command` directly from `loop_credit.py record`.

## Evidence

Session reports: free-text `--reason` values failed with the missing-evidence diagnostic, and hand-assembled multi-reviewer `credit_command` handoffs quoted all reviewers into one argument (exit 2).

## Result

Invalid `--reason` values report their actual cause and accepted codes, and post-CI multi-reviewer retries parse unchanged.

## Watch

-

## Back-out

Revert `loop_credit.py` and `skills/_shared/review-loop.md`.
