---
type: "Change"
change_type: "changed"
title: "The builder and the plan verifier keep a test that ties two copies"
description: "The builder keeps the only test that ties two copies of one fact across languages or systems, and the plan verifier never calls it a cull."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-28T23:07:56-06:00"}
seq: 36
origin: "user"
kind: "user-rule"
components: ["skill/coder-core", "agent/plan-verifier"]
evidence: ["user rule", "code read"]
watches: []
asked: "2026-12-28: one fact in two places must be fixed, so the last check that keeps two copies equal must not go"
unmeasured: "No run has been made on these sentences or on the words cut from coder-core. Only the same rule in the test reviewer was measured."
queue: "1108"
---

## Change

- `claude/.claude/agents/plan-verifier.md`, Changed tests: the only test that holds two copies of one fact equal, when they cannot be one, is never a cull.
- `claude/.claude/skills/coder-core/SKILL.md`, Tests are yours: keep such a test. To stay at 1,421 words these went, each said elsewhere in the file or without effect of its own: "not implementation details", "Check your work", the example "a test whose case another covers", and a second "pins verbatim".

## Evidence

Both files told the agent to delete a test that repeats a constant or whose failure costs little. A test that one of them deletes is lost, even when the test reviewer keeps it.

## Result

Not measured.

## Watch

Nothing.

## Back-out

Revert the commit.
