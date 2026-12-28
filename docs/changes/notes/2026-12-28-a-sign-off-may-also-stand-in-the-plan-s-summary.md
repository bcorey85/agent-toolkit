---
type: "Change"
change_type: "fixed"
title: "A sign-off may also stand in the plan's summary"
description: "The global rule no longer says that a sign-off goes only in the plan's decision log, because the plan template asks for it in the summary too."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-28T04:36:00Z"}
seq: 20
origin: "session-report"
kind: "user-rule"
asked: "2026-12-28: the user approved, in UTC time, that the word only goes from the line on where a sign-off is recorded"
queue: "1087"
components: ["rule/global-claude-md"]
evidence: ["code read", "user rule"]
watches: []
---

## Change

- `claude/.claude/CLAUDE.md` (§ Ticket Acceptance Criteria): the word "only" is gone before "in the plan's decision log". Code, comments, fixtures and commit messages stay barred.

## Evidence

The rule and `skills/eng-spec/templates/spec-template.md` read side by side: the template asks for each changed ticket line in the summary, with who ruled and when. No failure observed.

## Result

A planner can follow both texts. The decision log stays the record. Not measured.

## Watch

Nothing.

## Back-out

Revert the commit.
