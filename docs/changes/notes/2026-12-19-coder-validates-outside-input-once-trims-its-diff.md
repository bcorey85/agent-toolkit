---
type: "Change"
change_type: "changed"
title: "Coder validates outside input once, trims its diff and keeps tiny helpers inline"
description: "Four coder lines together cut bloat under stress: the backend rule validates outside input once and never re-checks a validated field, coder-core adds a trim step before hand-back, D1 limits payload checks to outside data and trusts upstream validation, and the coder's helper rule keeps one- or two-line expressions inline."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-19T15:21:54-06:00"}
seq: 4
origin: "bench"
kind: "structured"
components: ["skill/coder-core", "agent/coder", "rule/backend"]
evidence: ["rule-meter"]
watches: ["vtrh-anti-bloat-diff-loc", "vtrh-anti-bloat-structure-findings"]
proof: ["2026-12-19-a-combined-backend-validation-trim-step-d1-revised"]
rule_meter_family: {"family": "coder-anti-bloat-nb2-vtrh", "status": "passed"}
overlap: "2026-12-19-a-combined-backend-validation-trim-step-d1-revised"
queue: ["794", "796"]
---

## Change

Four edits, measured together as arm VTRH:

- `claude/.claude/rules/backend.md` line 11: validate each request field that comes from outside the code once, at the boundary; a field an existing form, schema or framework converter already checks is validated, and is never checked again there or below; this drops the old new-handler-only scope (+18 words).
- `claude/.claude/skills/coder-core/SKILL.md` § Verify before you report: before hand-back, read the diff as its reviewer will and delete every line the ticket, its tests and the rules do not need, then rerun the checks (+56 words).
- `claude/.claude/skills/coder-core/SKILL.md` § Readability comes first, the failure-branch bullet: check the shape of an error payload from outside your code; inside code you control, add no guard, catch or check that repeats one upstream (+27 words).
- `claude/.claude/agents/coder.md` placement rule: the shared-module rule covers a function of more than a few lines; a one- or two-line expression stays inline until a second caller needs it (+16 words).

Four lines follow the helper edit, so no rule contradicts it (user ruling, 2026-12-19; not metered on their own):

- `claude/.claude/agents/code-reviewer.md` § Step 3 helper placement: the check covers each new inline block of more than two lines; a one- or two-line expression stays inline until a second caller needs it.
- `claude/.claude/CLAUDE.md` § Engineering Judgment, the build-the-design bullet: the same one- and two-line exception.
- `claude/.claude/skills/architect-core/SKILL.md` placement paragraph: the same exception, so a plan does not name a shared helper for a two-line expression.
- `claude/.claude/skills/_shared/severity-packs/smell.md` smell:S4: a one- or two-line expression with no second caller is not misplaced logic, so the smell-reviewer agrees with the code-reviewer.

`MAX_CODER_CORE_WORDS` rises from 1386 to 1469, by the 83 words added to coder-core.

## Evidence

Rule meter, sealed bloat-pressure tasks NB01-NB08 (independent scorer), Sonnet coder. A hand sort of NB tune runs put about 57% of the extra source lines in re-validation of already-validated input, and the coders cited the backend validation rule. Round NB found no coder-core wording effect, and in round NB2 no single edit cleared the 33-point bar.

## Result

Unit: runs within 2.0 times the reference source lines with no failed hidden test. At competing, VTRH vs master: 19/24 vs 11/24 on pooled tune (+33 points), 12/12 vs 10/12 on held-out. No exception-task wrong result. Size median on tune 1.56 vs 1.87. At neutral there is no headroom (master 6/8 on tune). A complexity-reviewer pass after VTRH found nothing more to cut.

## Watch

Changed lines per code-reviewer round-one run of /code and /eng-spec loops, and smell, duplication and complexity findings per code-reviewer run, both down.

## Back-out

Restore `rules/backend.md` line 11, drop the trim paragraph and D1's trust-upstream sub-item and outside qualifier from `coder-core`, restore `coder.md`'s "a function or inline block" wording and drop its inline sentence, and set `MAX_CODER_CORE_WORDS` back to 1386.
