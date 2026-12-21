---
type: "Change"
change_type: "changed"
title: "reflect: name a generic section in its skip example"
description: "The /reflect skip example said the Vue sections; ENGINEERING.md no longer has any, so the example now names the UI sections in a repo with no frontend."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-21T07:51:57-06:00"}
seq: 2
origin: "user"
kind: "fix"
components: ["skill/reflect"]
evidence: ["user request"]
watches: []
asked: "2026-12-21: the user had the Vue-specific guidance in ENGINEERING.md made generic, then asked to fix the skill example to match"
unmeasured: "Wording of an example only; no behavior to measure"
---

## Change

- `claude/.claude/skills/reflect/SKILL.md` step 2: the skip example reads "the UI sections in a repo with no frontend" in place of "the Vue sections in a repo with no Vue".

## Evidence

User request, 2026-12-21, after ENGINEERING.md dropped its Vue, Pinia and TanStack names (agent-evals e5ab9a8f).

## Result

The example now names sections ENGINEERING.md has.

## Watch

None.

## Back-out

Revert the one line.
