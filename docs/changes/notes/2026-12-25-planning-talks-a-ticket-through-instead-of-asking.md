---
type: "Change"
change_type: "changed"
title: "Planning talks a ticket through instead of asking a list of questions"
description: "Phase 5 of /eng-spec opens with what it found and the ways the feature could go, each with what it does, its risk and its size, in place of a message with up to three questions."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T11:00:11-06:00"}
seq: 12
origin: "user"
kind: "user-rule"
components: ["skill/eng-spec"]
evidence: ["user rule", "home evidence"]
watches: []
asked: "2026-12-25: the user turned down the form of the planning interview, because it was still a list of questions, and asked for a conversation that branches: the bigger picture, what was found, the ways it could go with what each does, its risk and its size, and room to add something. The session answers the small questions from that (relayed by the orchestrating session)"
unmeasured: "No model has run this text and the rule meter did not run. Three openings were written by hand from the same page."
---

## Change

- `phases/5-interview.md`, steps 12 to 12d. The session works out what it found that changes how the ticket looks, and two or three ways it would really build that differ in what they do, what they risk or how big they are.
- The conversation is as long as the ticket is open. A fix gets none, a scoped feature one or two turns. An idea that nobody has worked out yet gets several: its ways are different things to build, and each answer narrows them.
- One way worth building and no scope warning: no conversation. The session writes its own reading of the purpose under `## Intent`. It used to send nothing and write nothing. The same holds for a user who said to decide everything.
- The opening says which product and what the ticket adds, what was found, and each way with its risk, its size and each ticket line it drops. It names the way the session would build and ends on one fixed line: does one of these seem good, or is there anything to add. The overview with counts, the numbered questions, the limit of three and the rule against a recommendation are gone.
- A pick settles it, and so does "go", "you decide" or "I don't care". Something added or corrected brings the ways back as they are now. Every other doubt and every line of the queue goes to Phase 5b.
- The session ends the conversation and saves what gets built, what does not, and each changed ticket line. "Go" accepts the way it named. A ticket line that this way drops becomes a ⚠ line, which waits for its own yes in Phase 7.
- When the talk ends on a way the architect did not explore, the architect is asked for a brief on it before the decisions are settled.
- An open scope warning gives the ways. It is still asked in Phase 7 when it is seen later.
- `4-explore.md`: an architect with no open decision no longer skips Phase 5. A settled design does not say that the feature is the right one.
- `5b-decisions.md`: the session answers the small questions by what serves the conversation best. A queue line that an answer makes moot is ticked with that answer.
- `7-handoff.md` and the spec template: the read-back and the summary open with what the work is for. The summary also carries what is not built and each changed ticket line with who ruled, because the plan reviewer reads the plan and not the decision log.
- The phase no longer reads § Follow the answer of the `interview` skill. That section says to hear the intent before recommending, and the opening now recommends.

## Evidence

user rule: see `asked`.

home evidence: one long conversation of one person with an agent, 127 answered turns, sorted by one reader. After named choices (A, B, C), 6 of 38 answers held something nobody had asked for or a correction, and 5 fell flat. After a concrete case asked openly it was 14 of 29, and 3 fell flat. After a question about the person's own past or habits it was 4 of 9, and none fell flat. Half of the 14 flat answers came where the agent had asked for a judgment without the fact that decides it. The user has since asked for the ways and a plain choice between them, so the text follows the user and not this count.

## Result

- Not run. The earlier form's results (31 of 33 questions worth asking, none on complete tickets) do not carry over.
- Another model attacked the page this text is made from, asked where it would annoy a busy person. It named nine places. Eight were changed and one in part: it wanted the ask to be a choice, which the user has since asked for as well.

## Watch

-

## Back-out

Revert the commit.
