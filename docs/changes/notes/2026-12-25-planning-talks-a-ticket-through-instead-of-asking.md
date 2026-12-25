---
type: "Change"
change_type: "changed"
title: "Planning talks a ticket through instead of asking a list of questions"
description: "Phase 5 of /eng-spec opens a conversation about what the feature is for and where it could go, with one open ask, in place of a message with up to three questions."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T11:00:11-06:00"}
seq: 12
origin: "user"
kind: "user-rule"
components: ["skill/eng-spec"]
evidence: ["user rule", "home evidence"]
watches: []
asked: "2026-12-25: the user turned down the form of the planning interview, because it was still a list of questions, and asked for a conversation that branches: why the feature exists, other ways it could go, how it fits the product, and what comes up by talking (relayed by the orchestrating session)"
unmeasured: "No model has run this text and the rule meter did not run. Three openings were written by hand from the same page."
---

## Change

- `phases/5-interview.md`, steps 12 to 12d. The session works out what the ticket is for, what it found that changes how the ticket looks, the ways it would really build, and one ask that tells those ways apart. An ask whose likely answers all lead to the same plan is dropped.
- No ask and no scope warning: no conversation. The session writes its own reading of the purpose under `## Intent`. It used to send nothing and write nothing. The same holds for a user who said to decide everything.
- The opening is prose with one open ask at its end. It names the way the session would build and each ticket line a way drops. The overview with counts, the numbered questions, the limit of three and the rule against a recommendation are gone.
- The reply follows the answer. A new ask must come out of that answer. Every other doubt and every line of the queue goes to Phase 5b.
- The session ends the conversation and saves what gets built, what does not, and each changed ticket line. "Go" accepts the way it named and the ticket lines it said that way drops. A change the user did not rule on becomes a ⚠ line for Phase 7.
- When the talk ends on a way the architect did not explore, the architect is asked for a brief on it before the decisions are settled.
- An open scope warning gives the ways. It is still asked in Phase 7 when it is seen later.
- `4-explore.md`: an architect with no open decision no longer skips Phase 5. A settled design does not say that the feature is the right one.
- `5b-decisions.md`: a queue line that an answer makes moot is ticked with that answer.
- `7-handoff.md` and the spec template: the read-back and the summary open with what the work is for. The summary also carries what is not built and each changed ticket line with who ruled, because the plan reviewer reads the plan and not the decision log.
- The phase no longer reads § Follow the answer of the `interview` skill. That section says to hear the intent before recommending, and the opening now recommends.

## Evidence

user rule: see `asked`.

home evidence: one long conversation of one person with an agent, 127 answered turns, sorted by one reader. After named choices (A, B, C), 6 of 38 answers held something nobody had asked for or a correction, and 5 fell flat. After a concrete case asked openly it was 14 of 29, and 3 fell flat. After a question about the person's own past or habits it was 4 of 9, and none fell flat. Half of the 14 flat answers came where the agent had asked for a judgment without the fact that decides it. Other ways for a feature to go, and its place in the product, hardly came up in it, so that part of the text rests on the user's request alone.

## Result

- Not run. The earlier form's results (31 of 33 questions worth asking, none on complete tickets) do not carry over.
- Another model attacked the page this text is made from, asked where it would annoy a busy person. It named nine places. Eight were changed and one in part: it wanted the ask to be a choice, and the ask stays open.
- `SKILL.md` and the largest phase go from 1,487 to 1,472 words of the 1,500 allowed.

## Watch

-

## Back-out

Revert the commit.
