---
type: "Change"
change_type: "changed"
title: "Review loop passes reason code to record-phase and reads credit_command from JSON"
description: "review-loop.md specifies the loop reason code for loop_credit.py record-phase and reads credit_command from loop_credit.py record JSON instead of hand-assembling it."
generated: {"by": "antigravity/gemini-neon-medium", "at": "2026-12-21T00:08:08-06:00"}
seq: 1
origin: "session-report"
kind: "procedure-rule"
components: ["skill/review-loop"]
evidence: ["loop_credit run"]
watches: []
proof: ["2026-12-20: ran claude/.claude/scripts/review/loop_credit.py record-phase and record in tests/scripts/test_plan_edit.py and tests/scripts/test_review_driver_credit.py; record-phase rejected a free-text --reason naming accepted CREDITED_REASONS codes, and record printed a shlex-joined credit_command with separate --reviewers arguments that parsed unchanged on retry."]
queue: "878"
---

## Change

`claude/.claude/skills/_shared/review-loop.md` specifies that `loop_credit.py record-phase --reason` takes the loop's reason code (`no_actionable_findings`, `all_asks_rejected`, `all_fixes_skipped`, or `max_rounds_reached`, never free text), that `loop_credit.py record --reviewers` takes separate unquoted reviewer arguments, and that `credit_command` is taken directly from the JSON output of `loop_credit.py record`.

## Evidence

The proof runs verified `loop_credit.py record-phase` rejects free-text reasons with the accepted code list and `loop_credit.py record` prints a `credit_command` that parses unchanged with multiple reviewers.

## Result

Close handoffs no longer hand-assemble `credit_command` or pass free-text sentences to `record-phase --reason`.

## Watch

-

## Back-out

Revert `claude/.claude/skills/_shared/review-loop.md`.
