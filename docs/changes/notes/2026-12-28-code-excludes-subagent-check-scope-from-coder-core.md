---
type: "Change"
change_type: "fixed"
title: "Code excludes subagent check scope from coder-core inheritance"
description: "/code keeps its own check scope (changed code, unchanged callers, changed screens, whole suites left to CI) instead of inheriting coder-core's changed-files-only limit."
generated: {"by": "antigravity/gemini-neon", "at": "2026-12-28T04:06:00Z"}
seq: 2
origin: "session-report"
kind: "fix"
queue: "1087"
components: ["skill/code"]
evidence: ["code read"]
watches: []
---

## Change

- `claude/.claude/skills/code/SKILL.md`: added `changed-files-only checks` to the list of subagent-only parts of `coder-core/SKILL.md` that `/code` does not inherit, keeping whole-suite/build bans and other verification rules intact.

## Evidence

The two texts read side by side (`skills/code/SKILL.md` requiring tests of unchanged callers and blocking plan runs vs. `skills/coder-core/SKILL.md` restricting tests to changed files only). No failure observed.

## Result

`/code` follows its own test scope without conflicting with `coder-core/SKILL.md`, while whole suites remain with CI. Not measured.

## Watch

Nothing.

## Back-out

Revert the commit.
