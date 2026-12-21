---
type: "Change"
change_type: "fixed"
title: "A phase with no reviewer ticks from its targeted-check evidence, with no review-credit call"
description: "plan_edit.py tick accepts a phase when its targeted check passed on the current tree; loop_credit.py record-phase and the targeted-review.json marker are deleted."
generated: {"by": "claude-code/claude-sonnet-5-5", "at": "2026-12-21T10:00:00-06:00"}
seq: 1
origin: "user"
kind: "fix"
components: ["skills/code", "skills/_shared/review-loop", "scripts/code/plan_edit", "scripts/review/loop_credit"]
evidence: ["auto mode denied the compound record-phase call for a phase whose scope sent no reviewer, so the tick could not happen without a human"]
watches: []
test: "tests/scripts/test_plan_edit.py"
proof: []
asked: "2026-12-21: the user asked for #910 fixed so the v1.11.0 bench cell can run"
overlap: "none"
queue: "910"
---

## Change

- `plan_edit.py tick` reads `full_check_receipt.current_phase_evidence` directly: a completed targeted check of this plan, phase and base on the current tree (with green CI when deferred) lets the phase tick. A phase with no such check is refused with a message to rerun `full_check.py --targeted`.
- `loop_credit.py record-phase`, `full_check_receipt.record_phase_completion`, `phase_review_completed` and the `code-phase/targeted-review.json` marker are deleted. `review_driver.py` blocks a clean phase-scope review only when that evidence is missing.
- `claude/.claude/skills/_shared/review-loop.md` and `claude/.claude/skills/code/SKILL.md` no longer tell the fork to run `record-phase`.

## Back-out

Revert this change.
