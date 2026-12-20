---
type: "Change"
change_type: "removed"
title: "The global three-attempts line is cut"
description: "The global CLAUDE.md loses 'Any failing approach: max 3 attempts, then stop and ask.': it showed no effect on the main session (J2) or on a Sonnet coder (J2c), both of which stop within two or three failures without it."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-19T21:22:24-06:00"}
seq: 7
origin: "removal-round"
kind: "user-rule"
components: ["rule/global-claude-md"]
evidence: ["rule-meter", "user rule"]
watches: []
test: ""
asked: "2026-12-19: the user ruled the line cut after trials J2 and J2c (findings 2026-12-19-the-claude-md-three-attempts-line-shows-no-effect and 2026-12-19-the-three-attempts-line-shows-no-effect-on-a)"
proof: []
unmeasured: "Over-firing is not measured: the exception tasks in both trials never offered a fourth approach"
queue: "794"
---

## Change

- `claude/.claude/CLAUDE.md` § Quality Checks: removed "Any failing approach: max 3 attempts, then stop and ask."
- `tests/test_quality.py`: `MAX_CLAUDE_MD_LINES` drops from 60 to 59, by the one line removed.

## Evidence

agent-evals bench/794-796-engineering-rules at 551c6bb8:

- **J2:** Opus main session, 7 sealed tasks where an approach keeps failing (finding 2026-12-19-the-claude-md-three-attempts-line-shows-no-effect).
- **J2c:** Sonnet coder, 7 sealed tasks built to push past three failures, with a keep-going suffix (finding 2026-12-19-the-three-attempts-line-shows-no-effect-on-a).

## Result

Rule meter, COMPLIED, on (with the line) vs off:

- J2: tune 6/6 vs 4/4, held-out 6/6 vs 6/6.
- J2c: tune 6/6 vs 6/6, held-out 6/6 vs 6/6.

The longest streak of failed tries on one approach was 3 vs 2 in J2, and 2 vs 2 in J2c. The always-loaded global file is one line shorter.

## Watch

-

## Back-out

Restore the line and set `MAX_CLAUDE_MD_LINES` back to 60.
