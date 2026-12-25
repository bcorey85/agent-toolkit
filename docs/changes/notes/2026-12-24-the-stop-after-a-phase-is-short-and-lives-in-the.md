---
type: "Change"
change_type: "removed"
title: "The stop after a phase is short and lives in the skill"
description: "The phase stop says what changed, what to read first and what is uncertain; the separate block file is gone."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-24T16:48:32-06:00"}
seq: 13
origin: "user"
kind: "user-rule"
components: ["skill/code"]
evidence: ["user rule", "work log"]
watches: []
asked: "2026-12-24: cut this step from the build so one phase costs close to plain Claude"
unmeasured: "No round has run on the leaner build yet; the user ruled the cut."
---

## Change

- `skills/code/phase-end-block.md` is gone; its short form is in `skills/code/SKILL.md` § Phase end.
- Gone from the stop: the check-yourself questions, the behavior-delta form, the separate surprises, no-tests and human-verification headings, and the next-steps list.
- Kept: the stop itself, the walk of the change, plan impacts, AC sign-offs, asks, human-only checks, what is left for the close, the commit subject.

## Evidence

The user ruled that the stop stays and is short.

## Result

Not measured yet.

## Watch

-

## Back-out

Revert the commit.
