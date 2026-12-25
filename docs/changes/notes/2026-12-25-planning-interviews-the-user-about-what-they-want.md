---
type: "Change"
change_type: "added"
title: "Planning interviews the user about what they want, before the design"
description: "/eng-spec asks what the user wants before the design: one message with what surprised it and at most three open questions about concrete cases, and no message when the ticket leaves nothing open."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T09:53:41-06:00"}
seq: 9
origin: "user"
kind: "user-rule"
components: ["skill/eng-spec", "skill/interview", "agent/spec-criteria", "skill/adr"]
evidence: ["user rule", "home evidence"]
watches: []
asked: "2026-12-13: the user approved this opening message for planning after the interview that wrote their engineering guide, and asked for it to be built. 2026-12-25: the user said that planning asks in order to find out what they want, and that its questions had become noise"
unmeasured: "The rule meter did not run. Whether a build from such a plan needs fewer changes is not known."
---

## Change

- `phases/5-interview.md` is new and holds steps 11 to 12c and the scope warning. The rest of `5-decisions.md` is now `5b-decisions.md`.
- The session walks through the finished work as the people who use and run it, private details that go out or can never be erased included. It keeps a moment only when the ticket, the research, the code and the repo's own documents leave it open, it comes up in ordinary use, and two plans that both meet every ticket line would build different things. How to build it, a name, a limit, a test and an approval are never kept.
- One message: an overview with counts, what surprised it, and at most three questions of at most 60 words. Each is a concrete situation with values the app would show and an open question. No recommendation, no default, no request for a yes to the design. A surprise is looked up again before it is sent, and says which part could not be checked.
- A scope warning known by then goes first and keeps its recommendation. It now also names the smallest path the ticket allows.
- Nothing kept and no scope warning: no message. The user already said to decide everything: no message, and the session's own readings are shown at the end.
- The answers are written under `## Intent` in the decision log before anything else, in the user's words, each with the narrowest reading. An answer that leaves two plans open gets one more message, with one detail of the same situation changed. The next message opens with the readings.
- The answers bind the plan: the architect gets them with the log, the spec's summary carries them, `spec-criteria` turns each behavior they name into a criterion, and the read-back at the end opens with them. An answer that drops or changes a ticket line is the ruling on it. A decision record keeps each answer that later work must keep, in the user's words.
- `SKILL.md` § Who rules names the interview as the first of the three ways the user rules. A ticket line reworded so that another result passes it now needs their ruling too; it covered only a dropped or narrowed one.
- Prior work is read when the decision log is opened, before the interview.
- The questions follow § Follow the answer of the `interview` skill, read by path, so there is one text for how to ask.

## Evidence

user rule: the opening message is the one the user approved on 2026-12-13, after the interview that wrote their engineering guide. What shipped that day was a few lines inside the old decision list.

home evidence: in the eight plans since, 143 of 145 questions came with a recommendation to accept, and no answer changed a plan.

## Result

- Planning ran up to its first message on 18 tickets: twelve of one person's app, two written for two open-source apps, and four made from issues that users of those two apps had opened. Two judges who had not written the text read every message, apart, and were not told the bar.
- By the first wording 14 tickets gave 36 questions. Both judges found 27 worth asking and 8 spam. 18 of 22 surprises were true. Two tickets that spell everything out still got a message.
- By the present wording the same 14 gave 25 questions, 23 worth asking and 2 spam. 21 of 23 surprises were true, one of them shown only by a later decision record. The tickets that spell everything out got no message.
- The four tickets that no wording had seen gave 8 questions, all worth asking, and 8 true surprises. One surprise is the answer that closed the public issue, and two questions were raised by others on the issue later.
- On the eight tickets that had been planned before, it asks 18 questions, where planning had asked 145.
- Two plans were carried to the end with made-up answers. They stopped twice each, for 4 and for 6 questions and rulings, and passed the plan check. The answers became seven and five acceptance criteria.
- One more plan was made for a user who had said to decide everything. It asked nothing, wrote three readings of its own under `## Intent`, and ended on one message with seven settled decisions to check.
- Still missed in four of five tickets where it came up later: who may see or keep a client's data. The narrow choice is made and shown at the end.
- The text was then split into two phase files without another wording, except for the smallest path in a scope warning. Three tickets were run again. Two gave a message of the same kind, two questions each. The third spells everything out and still got one question, about what to do with old records, which both judges had called spam in the first round.

## Watch

-

## Back-out

Revert the commit.
