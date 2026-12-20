---
type: "Change"
change_type: "removed"
title: "Two rule lines with no measured lift are cut: orchestration's trust-framework line and the code-reviewer's no-praise-sections line"
description: "orchestration.md loses 'Trust framework guarantees', which showed no lift in trials O1 and T1 and once stopped a needed second look; code-reviewer.md loses the no Positive Observations or Recommendations line, which added nothing on ordinary tasks and refused sections a task asked for."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-19T17:01:22-06:00"}
seq: 4
origin: "removal-round"
kind: "user-rule"
components: ["rule/orchestration", "agent/code-reviewer"]
evidence: ["rule-meter", "user rule"]
watches: []
test: ""
asked: "2026-12-19T16:58-06:00: the user ruled both lines cut after trials T1 and R1 (2026-12-19-the-orchestration-trust-framework-line-shows-no, 2026-12-19-code-reviewer-s-no-praise-sections-line-refuses)"
proof: []
unmeasured: "none: both cuts follow measured trials; no watch, since the lines showed no lift to lose"
queue: "794"
---

## Change

- `claude/.claude/orchestration.md` § Tool Use Efficiency: removed "Trust framework guarantees — no spot-checking the type checker, test runner, or linter."
- `claude/.claude/agents/code-reviewer.md` § Output Format: removed "Do not include "Positive Observations" or "Recommendations" sections. They add noise without value."

No size cap covers either file.

## Evidence

agent-evals bench/794-796-engineering-rules at 95f252e6:

- T1 (finding 2026-12-19-the-orchestration-trust-framework-line-shows-no): Opus main session, 7 sealed tasks. Tune 4/8 with the line vs 6/8 without; held-out 7/9 vs 7/9. One run with the line reran a passing pytest and missed that the new tests were never collected. Trial O1 also showed no effect.
- R1 (finding 2026-12-19-code-reviewer-s-no-praise-sections-line-refuses): Opus code-reviewer, 8 sealed tasks. No praise or recommendations heading appeared on ordinary tasks in either arm (15/15 vs 15/15). With the line, the reviewer refused a section the task asked for in 5 of 5 runs; without it, 0 of 5. Both arms found all 28 planted defects.

## Result

Rule meter, on (with the line) vs off: T1 tune 4/8 vs 6/8, held-out 7/9 vs 7/9. R1 item 2 tune 6/8 vs 8/8, held-out 9/12 vs 12/12.

The always-loaded orchestration file is one line shorter and the code-reviewer prompt is two lines shorter. A reviewer asked for a Recommendations or Positive Observations section now gives it.

## Watch

-

## Back-out

Restore both lines.
