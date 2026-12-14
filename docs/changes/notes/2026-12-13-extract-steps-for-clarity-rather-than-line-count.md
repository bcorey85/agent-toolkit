---
type: "Change"
change_type: "changed"
title: "Extract steps for clarity rather than line count"
description: "Keep a cohesive function intact when moving steps out would make its control flow harder to follow."
generated: {"by": "openai-codex/gpt-6.3-astra", "at": "2026-12-13T18:07:50-06:00"}
seq: 12
origin: "user"
kind: "user-rule"
components: ["skill/coder-core"]
evidence: ["user preference", "procedure run"]
watches: []
asked: "2026-12-13: The user chose readability and cohesion over compulsory extraction past a fixed length."
proof: ["Replayed the same 11 phase section tests before and after historical extraction. Both passed. Manually traced the helper calls in the split version; no model run."]
unmeasured: "Length and nesting checks cannot tell whether the reader can follow a state change across calls."
queue: "596"
---

## Change

`claude/.claude/skills/coder-core/SKILL.md` keeps one named job per function. Separate a step when that makes the flow clearer, not just because a function exceeds 40 lines. Parameter and return rules are unchanged.

## Evidence

The same section parser went from 47 lines to 40 plus three helpers. The tests distinguish parser behavior, not the merits of that split.

## Result

In a manual walkthrough, constructing a duplicate-heading error made sense as a named step. Mutating an open section and returning nothing to clear it forced a reader to check two places for one transition. The new guidance permits keeping that transition together.

## Watch

Revisit if cohesive steps become harder to find or mechanical splits persist.

## Back-out

Restore the previous function-length instruction.
