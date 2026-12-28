---
type: "Change"
change_type: "fixed"
title: "Eng-spec interview records a relay's attributed paraphrase in lanes"
description: "Phase 5 of /eng-spec now accepts a relay's attributed paraphrase under ## Intent when running in a lane, matching orchestration's ban on forwarding raw user quotes."
generated: {"by": "antigravity/gemini-neon", "at": "2026-12-28T04:09:00Z"}
seq: 5
origin: "session-report"
kind: "fix"
queue: "1087"
components: ["skill/eng-spec"]
evidence: ["code read"]
watches: []
---

## Change

- `claude/.claude/skills/eng-spec/phases/5-interview.md` (step 12d): allowed recording "the user's words (or a relay's attributed paraphrase)" with the date under `## Intent`.

## Evidence

The two texts read side by side (`orchestration.md` forbidding forwarding the user's words to a lane vs. `skills/eng-spec/phases/5-interview.md` requiring "the user's words" under `## Intent`). No failure observed.

## Result

Direct sessions still record the user's words; lanes record the parent's dated, attributed paraphrase without inventing quotes. Not measured.

## Watch

Nothing.

## Back-out

Revert the commit.
