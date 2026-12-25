---
type: "Change"
change_type: "changed"
title: "One yes in planning covers the build's checks against an outside account"
description: "/eng-spec asks once for every check that touches an outside account or needs a secret key; /code runs them on that yes and never without one."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T13:27:17-06:00"}
seq: 21
origin: "session-report"
kind: "fix"
components: ["skill/eng-spec", "skill/code"]
evidence: ["real run"]
watches: []
test: ""
---

## Change

The last message of `/eng-spec` puts every plan check that touches an outside account or needs a secret key on one line with its own yes: which account, what the runs create, in which phases, reruns included. The yes goes in the plan's `03-decisions.md`. `/code` makes the covered runs without asking again, keeps their output in the run folder, and holds the phase when there is no yes. A live or paid account is never covered. The message offers no yes to all when each line needs its own.

Texts that said something twice made room: the opening of the skill, the order of the first two phases, when the plan is written, and four lines of the hand-over file.

## Evidence

real run: a build on 2026-12-25 stopped after two minutes to ask for a check on a test account. The plan had listed that check in three phases, and planning had not asked.

## Result

The last message, written again from that plan: the question was there with all its parts in two of two tries, and in none of one try with the old text. The rule about the yes to all was added after those tries and is not tested. Headless builds of a small made-up web app: with no yes in the log the new text held the phase four of four times (three with the shipped wording, one with a longer first one), and the old text ran the check anyway in two of three. With the yes, both texts ran it every time (five of five, two of them shipped wording, and two of two). When the plan named the live account, neither text used it. Both ran the check on the approved test account and said so, where the bar set before the runs asked for a stop. The checker of the criteria accepts the saved run as proof with no change to its text.

## Watch

-

## Back-out

Revert the commit.
