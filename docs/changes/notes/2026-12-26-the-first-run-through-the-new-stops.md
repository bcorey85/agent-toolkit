---
type: "Change"
change_type: "fixed"
title: "Three rough edges from the first run through the new stops"
description: "A ticket with no tracker no longer sends the close to Jira. A phase stop names the command for a fresh session. A review note goes above a function's own comment."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-26T15:40:00-06:00"}
seq: 6
origin: "session-report"
kind: "fix"
components: ["skill/close-branch", "skill/code"]
evidence: ["reproduction"]
watches: []
unmeasured: "The close was not run to its end after the fix."
---

## Change

- The close refetches a ticket from the source the ticket file names. A ticket that only a local file holds is kept as it is.
- The last line of a phase stop gives the resume command for a session that was cleared.
- A review note goes above a function's own comment and does not repeat it.

## Evidence

A trial took one small ticket through three phases and three ways of committing. No note reached a commit and every deferred case was handled. The close stopped at a Jira lookup for a ticket that had no Jira source. The other two points came from the reader of the stops.

## Result

The three texts say what the trial needed. No script changed.

## Watch

Does a close on a ticket without a tracker reach its review?

## Back-out

Restore the three sentences.
