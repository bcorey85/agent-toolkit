---
type: "Change"
change_type: "fixed"
title: "The planning interview records a relayed answer as one"
description: "A lane that gets the user's answer through another session writes down the relayed answer, dated, with who gave it, not words it never saw."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-28T04:36:00Z"}
seq: 21
origin: "session-report"
kind: "user-rule"
asked: "2026-12-28: the user approved, in UTC time, that a session which gets an answer through another one records the relayed answer, its date and who gave it"
queue: "1087"
components: ["skill/eng-spec"]
evidence: ["code read", "user rule"]
watches: []
---

## Change

- `claude/.claude/skills/eng-spec/phases/5-interview.md` (step 12d): `## Intent` takes "the user's words or relayed answer", dated and attributed.

## Evidence

`orchestration.md` bars a parent session from sending the user's words, while step 12d asked the lane for them. No failure observed.

## Result

A direct session still records the user's words. A lane no longer has to present a paraphrase as a quote. Not measured.

## Watch

Nothing.

## Back-out

Revert the commit.
