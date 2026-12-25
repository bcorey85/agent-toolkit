---
type: "Change"
change_type: "changed"
title: "The docs reviewer runs on Sonnet"
description: "The docs reviewer runs on Sonnet in place of Haiku: on real changes it names twice as many of the false docs lines that had got through, with fewer false finds."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T09:09:20-06:00"}
seq: 10
origin: "bench"
kind: "structured"
components: ["agent/docs-reviewer"]
evidence: ["bench run"]
watches: []
proof: ["2026-12-25-sonnet-names-twice-as-many-of-the-false-docs-lines"]
unmeasured: "The work logs hold too few docs escapes to read, and a count of finds a run cannot tell a better reviewer from a louder one."
impact: {"metric": "quality", "before": 19, "after": 39, "unit": "false docs lines named, of 45 chances", "better": "higher", "finding": "2026-12-25-sonnet-names-twice-as-many-of-the-false-docs-lines"}
---

## Change

`model: sonnet` in place of `haiku` in `skills/_shared/reviewer/packs/docs.md`, and `agents/docs-reviewer.md` is built from it again. The text, the tools and the duty are the same. pi names its own model for this seat and does not change.

## Evidence

Thirteen real changes from four repos hold 15 docs lines that were false and that no review had caught. Each model reviewed each change three times with the same text, prompt and effort. Two judges who did not know the model read every report.

| | Haiku | Sonnet |
|---|---|---|
| False lines named, 45 chances | 19 | 39 |
| Other true finds worth a fix, both judges | 36 | 80 |
| False finds for each true one | 0.045 | 0.016 |
| Dollars a run, list price | 0.03 | 0.45 |
| Minutes a run, median | 1 | 1 |

The bar was fixed before the first run and holds on every point.

## Result

More of the false lines that reach this seat are named. The fix step gets about 2.4 more finds a review, 1.3 of them worth a fix. Hard lines stay hard: on seven from two finished branches, most of them false because another place now does the same thing, Sonnet names 3 of 21 chances, Haiku 1.

## Watch

None. The bench is the proof.

## Back-out

Set `model: haiku` in the pack and run `python3 claude/.claude/scripts/tools/build_prompts.py`.
