---
type: "Change"
change_type: "changed"
title: "Trace what a forwarding layer contributes before removing it"
description: "Distinguish a redundant hop from a useful domain entry point during simplification."
generated: {"by": "openai-codex/gpt-6.3-astra", "at": "2026-12-13T18:08:11-06:00"}
seq: 14
origin: "user"
kind: "user-rule"
components: ["agent/complexity-reviewer", "skill/refactor", "script/refactor-flow"]
evidence: ["user preference", "code inspection"]
watches: []
asked: "2026-12-13: The user wants unnecessary indirection challenged without losing meaningful domain boundaries or named decisions."
proof: ["At 143131fd, ran refactor_flow.py simplify-prep claude/.claude/skills/refactor/scripts/simplify_flow.py. The dispatch asks for forwarding layers without a job and retains the deletion and magnitude checks. This verifies the handoff, not reviewer judgment."]
unmeasured: "Counting callers or matching a reported location cannot tell whether removing a layer obscures an independent domain operation."
queue: "596"
---

## Change

`claude/.claude/agents/complexity-reviewer.md` asks what the caller can do directly. Reference counts remain required evidence, not a verdict. Keep named decisions and independent domain entry points. `claude/.claude/skills/refactor/SKILL.md` and the dispatch prompt from `claude/.claude/skills/refactor/scripts/simplify_flow.py` point to redundant forwarding rather than implementation count. No new dispatch.

## Evidence

After missing-code handling moved to a constructor, two helpers became field reads. Another single-caller helper still chose how to report missing or unreadable state.

## Result

The manual comparison identified the redundant lookups and preserved the separate reporting operation. The deletion proof, minimum size or concept, and test protections still apply. No model run.

## Watch

Revisit findings that propose removing useful ownership boundaries merely because they have one caller.

## Back-out

Restore the previous indirection examples and exclusions.
