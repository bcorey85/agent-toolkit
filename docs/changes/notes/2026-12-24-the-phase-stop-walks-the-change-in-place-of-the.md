---
type: "Change"
change_type: "removed"
title: "The phase stop walks the change in place of the file sorter"
description: "/code ends a phase with 3 to 6 stops it picks itself, and no longer invokes /stage."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-24T16:50:02-06:00"}
seq: 14
origin: "user"
kind: "user-rule"
components: ["skill/code"]
evidence: ["user rule", "work log"]
watches: []
asked: "2026-12-24: cut this step from the build so one phase costs close to plain Claude"
unmeasured: "No round has run on the leaner build yet; the user ruled the cut."
---

## Change

- `skills/code/SKILL.md`: no `/stage` call at the phase end. The builder picks 3 to 6 stops, each with what, why and what to question, and posts them with `hunk-notes`.
- One `/code` run builds one phase, ends its turn with the stop message and starts no other phase until the user has answered.

## Evidence

The sorter was a toolkit step that did nothing else on two real runs; the user keeps the walk.

## Result

Not measured yet.

## Watch

-

## Back-out

Revert the commit.
