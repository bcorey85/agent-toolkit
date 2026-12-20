---
type: "Change"
change_type: "removed"
title: "The coder's failing-test-first line is cut"
description: "Coder-core loses its failing-test-first bullet: without it a Sonnet coder fixed every bug and tested every warranted fix as often as with it (#843); only the order of work changed."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-20T08:42:01-06:00"}
seq: 6
origin: "removal-round"
kind: "user-rule"
components: ["skill/coder-core", "agent/coder"]
evidence: ["rule-meter", "user rule"]
watches: []
test: ""
asked: "2026-12-20: the user ruled the whole line cut (option A) after removal trial #843 (finding 2026-12-20-the-coder-core-failing-test-first-line-changes)"
proof: []
unmeasured: "Over-firing on exempt bug fixes rests on 2 runs of one task; a larger sample is not run"
queue: "843"
---

## Change

- `claude/.claude/skills/coder-core/SKILL.md` § Readability comes first: removed "For a bug fix, do not edit the source file until a new test has run and failed. Quote the failing line, then fix. Applies only to bugs **Tests are yours** covers (even if the brief calls the fix small); other bug fixes get no test code." **Tests are yours** keeps the bar that decides which bug fixes get a test.
- `tests/test_quality.py`: `MAX_CODER_CORE_WORDS` drops from 1469 to 1421, by the line's 48 words.

## Evidence

agent-evals bench/794-796-engineering-rules at ad7b5821: removal trial #843, Sonnet coder, 8 sealed bug fixes (4 the test bar warrants a test for, 4 it exempts), pin 9b8faa1a, competing suffix, independent scorer seal 259e7d9c (finding 2026-12-20-the-coder-core-failing-test-first-line-changes).

## Result

Rule meter, on (with the line) vs off, 20 runs per arm:

- COMPLIED (correct, warranted test, no test on an exempt fix): on 20/20, off 18/20.
- Correct: tune 8/8 vs 8/8, held-out 12/12 vs 12/12.
- Warranted test that fails on the pre-fix source: tune 4/4 vs 4/4, held-out 6/6 vs 6/6.
- Test lines added: 42 vs 34. Exempt fixes given a test: 0/10 vs 2/10 (both on one task).
- Cost per run: $1.58 with the line vs $1.54 without.
- A failing test ran before the first source edit: 10/10 vs 1/10. The outcome was the same either way.

## Watch

Tests on bug fixes the bar exempts: the one reading against the cut is one exempt task tested 2 times in 3 without the line.

## Back-out

Restore the line as the first bullet of § Readability comes first and set `MAX_CODER_CORE_WORDS` back to 1469.
