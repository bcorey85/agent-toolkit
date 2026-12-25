---
type: "Change"
change_type: "changed"
title: "The stop and close messages name every open point"
description: "The reply at a phase stop and the last message of a close each have a form of their own, with a line for every open point."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T13:30:57-06:00"}
seq: 19
origin: "session-report"
kind: "fix"
components: ["skill/code", "skill/close-branch", "shared/walk", "shared/display"]
evidence: ["real run"]
watches: []
test: ""
---

## Change

- `/code`: the reply at a phase stop has its own block beside the one of `stop.md`. New parts, plan changes and the start of the walk get one line each; every uncertain point, ask and check for a person gets a line of its own.
- `/close-branch`: the last message has its own block too. It names every effect on a user that stays, also when its criterion counts as met. The full close report holds such effects under Findings. The hand checks are one line that says how many there are; their steps are in the report.
- `walk.md`: the stops of a close are listed in the close report. The last message says how many there are and where to start.
- `display.md`: the 30 lines include blank ones, and a line holds 80 characters.

## Evidence

sealed run: one ticket on a copy of a web app, two phases built and one finished branch closed, claude-opus-5-6. Each message was compared with the full text the session had written to its file. Then the session was cut just before the message and wrote it again under the new text.

- Second phase stop, old text: half of one uncertain point missing (page templates never type-checked) and three joined on one line; 278 words, 29 lines at 167 columns, 41 at 81. New text: 9 of 9 there, one line each; 267 words, 31 and 39 lines.
- Last message of the close, old text: an effect on users missing (a send that falls due just before a restore is never sent) and a second one in part; 257 words, 27 lines at 167 columns, 35 at 81. New text: 5 of 5 effects there; 233 words, 27 and 33 lines.
- First phase stop and the close's stop for three asks, old text: nothing missing.

## Result

Nothing that was open is missing from the two messages written under the new text. The phase stop had 9 uncertain points, so it stays over 30 lines in an 81-column pane. That is right: a point never goes to meet the line count.

## Watch

-

## Back-out

Revert the commit.
