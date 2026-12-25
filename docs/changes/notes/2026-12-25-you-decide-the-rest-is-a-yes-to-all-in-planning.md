---
type: "Change"
change_type: "changed"
title: "You decide the rest is a yes to all in planning"
description: "After \"you decide\", \"you decide the rest\" or \"I don't care\", /eng-spec asks only what needs its own yes and lists every other open point as a line to check."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T13:57:27-06:00"}
seq: 23
origin: "session-report"
kind: "fix"
components: ["skill/eng-spec"]
evidence: ["home evidence"]
watches: []
unmeasured: "Only the last message was written again, from three saved plans of one ticket. No whole plan has run under this text. The rule meter did not run."
---

## Change

- `SKILL.md` § Who rules is the one place that says it: those words, before or in the talk, are a yes to all, for later lines too. Each ⚠ line without its own yes is ticked on the session's recommendation, marked `show`, and logged with the words and the date. The sentence at the end of step 18 is gone; steps 12a and 12d point to the rule.
- A table or an endpoint that the ticket needs is no added work and no ⚠ line. The old rule named both as examples of added work.
- Step 18: a ticket line that such a yes to all changed is always shown, on top of the four other lines to check. The user gave the words before they saw that change.
- Words were cut elsewhere in the three files. The planning tree stands at 1,500 and 8,694 words, under its ceilings of 1,500 and 8,700.

## Evidence

home evidence: three finished plans of one ticket, whose user had said "you decide the rest", ended on 7, 5 and 3 questions, each with "Rec: yes". One of each needed its own yes. The rule stood only at the end of the handoff text, and the runs had marked their lines ⚠ long before.

## Result

The last message was written again from the three saved plans, twice each:

| | Before | After, 6 messages |
| --- | --- | --- |
| Questions | 7, 5, 3 | 1 in each |
| Questions that need their own yes, lost | - | 0 |
| Screen rows at 80 characters | not counted | 27 to 31 (one over 30) |

- Every ticket line that the words had changed was shown in all six.
- The plan stays uncommitted while the one question is open, as step 18 says. After "yes" both plans tried were committed and handed off.
- Cost: 3.70 USD.

## Watch

-

## Back-out

Revert the commit.
