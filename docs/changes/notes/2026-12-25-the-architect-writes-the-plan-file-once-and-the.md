---
type: "Change"
change_type: "changed"
title: "The architect writes the plan file once and the session makes every later edit"
description: "In /eng-spec the architect writes spec.md itself, once, and returns its path. Gaps, rulings and repairs are edits of the main session, never a new message to the architect."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T12:19:25-06:00"}
seq: 17
origin: "session-report"
kind: "fix"
components: ["skill/eng-spec", "agent/architect", "skill/architect-core"]
evidence: ["real run"]
watches: []
test: ""
---

## Change

- The architect has `Write` and `Edit`. In Stage 2 it writes `spec.md` in the task folder by the spec template and the plan format, runs the plan check on it, and replies with the path, `DESIGN GAPS` and what it could not check. The old envelope of its report, which was not the form of the spec, is gone.
- After that reply the main session makes every change: gaps, rulings, and the repairs that the plan review asks for. It reads the code or runs the probe a change rests on first. The rule that a repair is never the session's own patch is gone.
- When the conversation leads to a design that the brief lacks, the session reads the code itself. It no longer wakes the architect for it.
- The one-screen message before the user's yes names each repair after the last review round that changed behavior. Until now only the handoff after the yes named such repairs.

## Evidence

real run: planning of a webhook ticket from the ticket alone on 2026-12-25, 49.8 minutes and 21.43 USD, of which the architect 10.67. It was woken three times after more than five minutes, the time a helper's cache lives, and paid 4.07 USD to write its own context again: 0.85, 1.50 and 1.72. It wrote the whole plan twice, as a draft file and as its report, about 20,000 tokens each. Four rulings sent back to it took 2.49 USD, the repairs after the review 3.10.

## Result

Smoke test on two tickets, one run a side, both sides going on from the same saved conversation. Counted from the last answer, first planning review in blockers / gaps:

| | Ticket 1, old | Ticket 1, new | Ticket 2, old | Ticket 2, new |
| --- | --- | --- | --- | --- |
| Minutes | 20.9 | 16.5 | 20.5 | 18.3 |
| USD | 9.81 | 8.21 | 11.64 | 9.19 |
| Architect, USD | 4.49 | 1.99 | 5.45 | 2.71 |
| Review round 1 | 5 / 11 | 2 / 12 | 1 / 6 | 2 / 5 |
| Review round 2 | 0 / 0 | 1 / 3 | 0 / 2 | 0 / 1 |

No ticket line and no answer was lost in either new plan. The rule was to drop the text on more blockers, read over both tickets and not by ticket: round 1 has 4 against 6. Ticket 2 has one more with the new text. From one run that is no signal, and both of its blockers stand in the architect's first draft, which this change does not touch. In ticket 1 the one blocker of round 2 came from the session's own repair. The first wake stays, because the conversation with the user is longer than the cache lives.

What it loses: the mind that made the design no longer checks each repair against the whole. After a DEEP plan's first review a fresh reviewer still reads the repairs; after a STANDARD plan's only review nobody does, so the user is told which repairs those are. The main session's context grows by the code it reads for its repairs.

## Watch

-

## Back-out

Revert the commit.
