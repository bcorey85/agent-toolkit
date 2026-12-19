---
type: "Change"
change_type: "removed"
title: "Coder core drops its readability-first paragraph and one-job bullet"
description: "Two coder-core readability items that showed no effect on delivered code with the rest of the setup present come out, 40 words, and the coder-core word cap drops by the same 40."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-19T00:02:27-06:00"}
seq: 1
origin: "removal-round"
kind: "structured"
components: ["skill/coder-core", "agent/coder"]
evidence: ["rule-meter"]
watches: []
asked: "2026-12-18: The user ruled that ENGINEERING rules with no measured effect leave the toolkit, and that every removal that frees words lowers the coder-core word cap by those words."
proof: ["2026-12-19-two-coder-core-readability-items-show-no-effect-on"]
unmeasured: "Opus coder and Vue stack not run; proven offline on rule-meter RC01-RC07."
rule_meter_family: {"family": "coder-core-removal-c3", "status": "passed"}
overlap: "2026-12-19-two-coder-core-readability-items-show-no-effect-on"
queue: "794"
---

## Change

Removed from `claude/.claude/skills/coder-core/SKILL.md` § Readability comes first the paragraph under the heading (only correctness and the criteria outrank readability) and the one-job-per-function bullet. `MAX_CODER_CORE_WORDS` in `tests/test_quality.py` drops from 1386 to 1346. The one-step and comments bullets stay.

## Evidence

Rule meter, Sonnet coder, competing level, independent scorer, seven tasks graded on mechanical readability measures of delivered code, four items cut together. Readability-first paragraph: tune 4/6 vs 4/6, held-out 3/3 vs 3/3. One job per function: tune 8/8 vs 8/8, held-out on 6/8 vs off 7/7. One-step (held-out 7/8 vs 4/7) and comments (convention comment 2/2 vs 0/2 on the exception task) were HOLD and stay.

## Result

No measured change without the two items. Readability-first paragraph: on 4/6 vs off 4/6 (tune), on 3/3 vs off 3/3 (held-out). One job per function: on 8/8 vs off 8/8 (tune), on 6/8 vs off 7/7 (held-out). Cost USD 3.18 on vs 3.49 off over 17 runs each.

## Watch

-

## Back-out

Restore the paragraph and the one-job bullet in `claude/.claude/skills/coder-core/SKILL.md` § Readability comes first and set `MAX_CODER_CORE_WORDS` back to 1386.
