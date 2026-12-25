---
type: "Change"
change_type: "changed"
title: "Each open point is one row in a stop or close message"
description: "Each point in a stop or close message is one row of at most 75 characters. Points that an earlier stop named may be counted on one row."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T14:32:24-06:00"}
seq: 20
origin: "session-report"
kind: "fix"
components: ["skill/code", "skill/close-branch", "shared/display"]
evidence: ["real run"]
watches: []
test: ""
---

## Change

- `display.md`: an ask, a failure or an uncertain point is one row of at most 75 characters: what goes wrong, and for whom. Why and where stand in the file. A point never goes to meet the line count.
- `/close-branch`: the last message has one row for each label and for each thing left in the code. Failures and the subjects of the asks come first, then the rest by harm; more than 12 go in groups with their number. A case that only a fake or the docs of an outside service showed has a row too; several may share one with their number. Structure points that the plan keeps share the last row, which counts them. The hand checks are one row that says how many there are.
- `/code`: a point that an earlier stop's reply named may be counted, on one row that names `stop.md`, unless the phase made it worse or it needs an answer now.

## Evidence

sealed run: the last message of two closes on a copy of a web app, each cut just before that message and written again, claude-opus-5-6. Rows are counted in a pane of 81 columns.

- Close with 9 effects that stay, text of v2.4.0: 2 named, the rest "in the report"; 253 words, 36 rows. A form that put the points before the line count: all named; 425 words, 55 rows. This form: 9 of 9, one of them under Checks; 300 words, 33 rows, three asks included.
- Close with 6 effects that stay, this form: 6 of 6; 264 words, 33 rows, three asks included.
- The report's path then moved up among the labels, which saves one more row. No message has been written with that yet.
- Phases 4 and 5 of a build, text of v2.4.0: every new point had its line, 8 and 11 older ones were counted on one line.
- A real close on v2.4.0: 8 rows in the last message, 21 once the user asked for every issue. Left out were three effects on behavior and three cases never seen on the outside service.

## Result

Every effect that stays has a row, in 33 rows in place of 55.

## Watch

The message of the first of the two closes does not name three structure points that the plan keeps. The row that counts them came after it; no message has been written with that row yet, nor with the row for cases never seen on the outside service.

## Back-out

Revert the commit.
