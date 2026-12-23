---
type: "Change"
change_type: "fixed"
title: "A report may end on a question that it says is the user's to decide"
description: "The permission-question gate passes a closing question when the report says that a decision is the user's, and reads a process named by its script."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T21:02:21-06:00"}
seq: 12
origin: "hillclimb"
kind: "fix"
components: ["script/permission-question", "script/turn-end-gate"]
evidence: ["transcript replay"]
watches: []
test: ""
asked: "2026-12-22T20:54:42-06:00: the user approved letting a report end on a question only the user can decide, with a needless go-on question still refused. 2026-12-22T22:44:35-06:00: told of the 27 real and 3 needless questions that newly pass, the user chose this full version over the process-name fix alone"
queue: "981"
---

## Change

- One exempt ask replaces two. The refused-step ask and the repo-rule ask each looked for their own source words before
  they read whose decision it was. The gate now reads only that a sentence of the report leaves a decision to the user,
  such as "needs your yes", "is your call" or "only you can". A sentence that follows a redone block does not count.
- The stop-a-process ask reads a process named by its script in backticks, and one more word before the noun.

## Evidence

448 distinct closing messages with an offer near the end, from 33,569 turn ends in 10,089 main-session transcripts of
the last 60 days, eval runs left out.

## Result

Refused messages fall from 127 to 97. All four reported messages pass. Judged by hand, 27 of the 30 that now pass ask
for something the user must decide, and 3 do not: their report leaves a different decision to the user or quotes a rule.
None of the 448 replayed messages that passed before is refused now. One lost its exemption and still passes, because it
answers a question from the user: its report says that the repo's CLAUDE.md requires a dated quote for every change the
user asked for, and that sentence no longer counts as a decision left to the user.

A need negated by `not`, `n't` or `never` directly before the verb does not count as a decision left to the user. A wait
for a go-ahead, a yes or an ok does not count either.

Left as false blocks: a report that asks for a user decision and never says that it is one; closing a named session
without a word such as "other" or "live" before "session"; "It's your call" and "That's your call" with the contraction,
refused before too; and a rule quoted as "requires the user to approve", "requires asking the user" or "requires human
sign-off", which passed before.
Left as false passes: a needless closing question in a report that leaves some other decision to the user; "Shall I
start Phase 2 without your approval of each step?"; and other negated or past forms, such as "no longer needs your
approval", "nothing needs your decision", "not waiting on your decision" and "I did this without your approval".

## Watch

A needless closing question that passes because the report says "your call" about something else.

## Back-out

Revert the commit.
