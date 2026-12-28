---
type: "Change"
change_type: "fixed"
title: "Coder core keeps tests for plan-named wording"
description: "The deletion rule in coder-core/SKILL.md now bans pinning wording only when no AC or plan names it, matching the requirement to test every stated behavior."
generated: {"by": "antigravity/gemini-neon", "at": "2026-12-28T04:07:00Z"}
seq: 3
origin: "session-report"
kind: "fix"
queue: "1087"
components: ["skill/coder-core"]
evidence: ["code read"]
watches: []
---

## Change

- `claude/.claude/skills/coder-core/SKILL.md` (§ Tests are yours): kept markdown prose unconditionally banned and narrowed the message-wording clause to "pins message wording or constant/registry values no AC/plan/request names".

## Evidence

The two texts read side by side (`skills/coder-core/SKILL.md` requiring one test per behavior the plan states vs. unconditionally deleting any test that pins verbatim markdown/message wording). No failure observed.

## Result

Tests that verify exact wording named by an AC or plan are kept; tests pinning uncontracted wording remain banned. Not measured.

## Watch

Nothing.

## Back-out

Revert the commit.
