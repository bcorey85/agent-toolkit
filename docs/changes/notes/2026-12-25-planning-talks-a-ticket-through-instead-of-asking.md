---
type: "Change"
change_type: "changed"
title: "Planning talks a ticket through instead of asking a list of questions"
description: "Phase 5 of /eng-spec lays out the areas where the user's view matters, the user picks the ones they care about, and those are talked through, in place of a message with up to three questions."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T11:00:11-06:00"}
seq: 12
origin: "user"
kind: "user-rule"
components: ["skill/eng-spec"]
evidence: ["user rule", "home evidence"]
watches: []
asked: "2026-12-25: the user turned down the form of the planning interview, because it was still a list of questions, and asked for a conversation that branches: the bigger picture, what was found, the ways it could go with what each does, its risk and its size, and room to add something. After seeing that form they asked for a list of areas to pick from, so that the session learns which ones they care about, and then a back and forth, without made-up options and without being asked what the product should do. The session answers the small questions from that (relayed by the orchestrating session)"
unmeasured: "No model has run this text and the rule meter did not run. Three openings were written by hand from the same page."
---

## Change

- `phases/5-interview.md`, steps 12 to 12d. The session lays out three to six areas where two sensible owners of the product would want different things, each with what it would do. The user picks the ones they care about. The rest is settled as shown and not raised again.
- Each picked area gets a short back and forth, one a turn, at most 120 words. The session says what it thinks, what it would build and what would prove it wrong, and the user reacts. The next turn says what the answer changes and brings the harder case it raises. It never asks what the product should do, and it never lists options.
- The length follows how open the ticket is. A ticket with no such area, as most small fixes, gets no conversation (one trial skipped a large change because the ticket was labeled a bug, so the label does not decide): the session writes its own reading under `## Intent`. An idea nobody has worked out gets more turns. There the session asks about the last time the problem really happened.
- "Go", "you decide" and "I don't care" end it. A ticket line that is dropped this way becomes a ⚠ line, which waits for its own yes in Phase 7. Every small doubt and every line of the queue goes to Phase 5b.
- When the talk ends on a way the architect did not explore, the architect is asked for a brief on it before the decisions are settled.
- An open scope warning is the first area. It is still asked in Phase 7 when it is seen later.
- `4-explore.md`: an architect with no open decision no longer skips Phase 5. A settled design does not say that the feature is the right one.
- `5b-decisions.md`: the session answers the small questions by what serves the conversation best. A queue line that an answer makes moot is ticked with that answer.
- `7-handoff.md` and the spec template: the read-back and the summary open with what the work is for. The summary also carries what is not built and each changed ticket line with who ruled, because the plan reviewer reads the plan and not the decision log.
- The phase no longer reads § Follow the answer of the `interview` skill. That section says to hear the intent before recommending, and the opening now recommends.

## Evidence

user rule: see `asked`.

home evidence: one long conversation of one person with an agent, 127 answered turns, sorted by one reader. After named choices (A, B, C), 6 of 38 answers held something nobody had asked for or a correction, and 5 fell flat. After a concrete case asked openly it was 14 of 29, and 3 fell flat. After a question about the person's own past or habits it was 4 of 9, and none fell flat. Half of the 14 flat answers came where the agent had asked for a judgment without the fact that decides it. The agent in it also listed the areas still to cover and named the one to start with, and the user steered from that list. A form with two or three designs to pick from was tried on three tickets and turned down by the user, because the designs read as made up.

## Result

- Not run. The earlier form's results (31 of 33 questions worth asking, none on complete tickets) do not carry over.
- Another model attacked the page this text is made from, asked where it would annoy a busy person. It named nine places. Eight were changed and one in part: it wanted the ask to be a choice.

## Watch

-

## Back-out

Revert the commit.
