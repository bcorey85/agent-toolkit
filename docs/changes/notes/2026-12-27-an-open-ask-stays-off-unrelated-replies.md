---
type: "Change"
change_type: "changed"
title: "An open ask stays off unrelated replies"
description: "display.md: an unchanged ask or command is not repeated on a reply about something else. It comes back at the next stop, or when the work cannot go on without it."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-27T20:30:00-06:00"}
seq: 9
origin: "user"
kind: "user-rule"
components: ["rule/display"]
evidence: ["census"]
watches: []
asked: "2026-12-27: the user said yes to this line"
unmeasured: "No run with the new line."
---

## Change

- `claude/.claude/display.md`, **Asks to the User**, gets two sentences: unchanged asks and commands stay off unrelated replies, and an open ask comes back at the next stop or when the work cannot go on without it.

## Evidence

census: two readers went through nine saved conversations around real builds. Thirteen open questions were asked again with no change, ten of them after the user had asked about something else.

## Result

Not measured.

## Watch

Does an open ask get lost because it is not repeated?

## Back-out

Revert the commit.
