---
type: "Change"
change_type: "changed"
title: "Shared reviewer core cut from 2,207 to 1,422 words"
description: "The core shared by the code, smell, docs, test and domain-language reviewers drops from 2,207 to 1,422 words: seventeen candidate cuts were benched, sixteen ship, and the plan-impact rule and every ladder rule stay."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-21T21:25:00-06:00"}
seq: 7
origin: "user"
kind: "user-rule"
components: ["agent/code-reviewer", "agent/smell-reviewer", "agent/docs-reviewer", "agent/test-reviewer", "agent/domain-language-reviewer"]
evidence: ["bench round", "user rule"]
watches: []
test: ""
asked: "2026-12-21: asked by the user (is every line of the reviewer core necessary; signed off on the cut lines, then on shipping)"
proof: []
unmeasured: "The domain-language seat was not in the bench; the exact shipped mix has three replays on one branch, the other short-core replays had one more cut."
overlap: "Changes the same core as 2026-12-21-reviewer-core-and-packs-ship-code-smell-and-docs, 2026-12-21-docs-and-domain-language-reviewers-run-on-the and 2026-12-21-test-reviewer-v2-folds-test-intent-in-and-makes; proven offline by finding 2026-12-21-six-runs-against-six-on-wh200-t2-the-shorter"
queue: "909"
---

## Change

- `claude/.claude/skills/_shared/reviewer/core.md`: cut the should-flag and should-not-flag examples, the stale tool state bullet, the "Before you report" questions, the consumer mapping table and repeated sentences. The impact bar, the pack-ownership paragraph and the plan-impact rule are shorter. Every core:M, core:S and core:N rule is unchanged. Rebuilt from it: `claude/.claude/agents/code-reviewer.md`, `claude/.claude/agents/smell-reviewer.md`, `claude/.claude/agents/docs-reviewer.md`, `claude/.claude/agents/test-reviewer.md` and `claude/.claude/agents/domain-language-reviewer.md`.
- `claude/.claude/skills/_shared/severity-core.md`: the impact bar takes the same short wording, and the header names who reads this copy of the ladder.
- `claude/.claude/scripts/review/review_loop_plan.py`: the JSON reviewer prompt tells a reviewer to grade by the ladder and pack in its own instructions, where it named `severity-core.md`, a second copy.
- `claude/.claude/skills/_shared/reviewer-calibration.md`: the header names its two real readers (complexity-reviewer and the opencode code-reviewer) and no longer says two copies change together.

## Evidence

Seat replays on saved review briefs, core text the only difference, blind judges. Held-out: findings `2026-12-21-909-held-out-a-reviewer-core-cut-from-2-207-to-1` and `2026-12-21-six-runs-against-six-on-wh200-t2-the-shorter`. The user signed off on each cut line and on shipping (2026-12-21).

## Result

- Three held-out branches, three replays each, every cut on: 96 should-or-above catches on the short core against 92 on the old one, must-fix 27 against 30.
- Largest branch, ten must-fix items, six replays per side: with the cuts on, 42 of 60 must-fix catches; with them off, 42 of 60. All catches 101 to 104 on against 100 off, no false alarm on either side.
- Not benched: the JSON prompt line, the `severity-core.md` and `reviewer-calibration.md` edits, and the domain-language seat.

## Watch

Must-fix catches and escapes per credited branch in the work logs, against the weeks before.

## Back-out

Revert this change to restore the 2,207-word core; `build_reviewers.py` rebuilds the five agents.
