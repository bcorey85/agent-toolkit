---
type: "Change"
change_type: "changed"
title: "Planning settles its own decisions and asks for approvals once, at the end"
description: "/eng-spec settles its own planning decisions and asks for the approvals that are the user's in one message at the end, beside at most seven settled decisions that would be costly if wrong."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T08:16:45-06:00"}
seq: 7
origin: "user"
kind: "user-rule"
components: ["skill/eng-spec", "agent/spec-criteria", "skill/architect-core"]
evidence: ["home evidence", "user rule"]
watches: []
asked: "2026-12-24: the user told planning, twice, to settle its questions itself and not to stop for them. 2026-12-25: the user ruled for one ask at the end of planning, and for fewer questions in it (both relayed by the orchestrating session)"
unmeasured: "The rule meter did not run. Two whole plans were made with this text, on answers that were made up."
---

## Change

`skills/eng-spec`:

- `SKILL.md` § Who rules is new and holds two lists.
  - The user rules on these, marked ⚠: a ticket line dropped or narrowed, whoever wrote the ticket; work the ticket does not imply; an act only the user can do; and, each with its own yes, a scope warning, a dependency change, existing data deleted or rewritten, something posted outside the repo, money spent.
  - The session rules on these and shows them, marked `show`: who may see or do something, personal data and credentials, a choice against an accepted decision record, a new or changed glossary word, a name stored for good, and product behavior that nobody has ruled on.
  - The session takes its own recommendation on everything else. Work it leaves out is listed. It neither asks about that work nor opens an issue for it.
- Phase 1 updates a plan it finds for the same ticket. It used to ask.
- Phase 2 reads the research and logs each surprise. The summary and its drill-down stop are gone. An `UNRESOLVED` research run is run once more, then reported.
- Phase 3 states scope and depth without a confirmation.
- Phase 5b (`5b-decisions.md`) settles the queue line by line and logs each decision with who ruled. The one list of the whole queue and its drill-downs are gone. The interview before the design, now Phase 5, has its own note.
- Phases 6 and 6.5 settle design gaps, damage-path questions and plan-review findings the same way. The walk of the drafted criteria with the user is gone. A ticket criterion keeps the ticket's words until the user has ruled.
- Phase 7 sends one message: the read-back in the owner's words, at most seven `show` lines under "Check these; starting the build accepts them" with what each costs if it is wrong and how many more the decision log holds, what was left out, then one block per ⚠ line. A ⚠ line on product behavior shows the outcomes on a real example first and its recommendation last, as the user chose in #537. Without a ⚠ line the message asks nothing and ends on the `/code` line.
- A yes to all covers every ⚠ line but those that need their own yes, which are marked. It used to cover no ⚠ line. The session asks again only about a line the reply left open or its repair opened. Nothing is committed or handed off before the reply. A user who has already told planning to decide everything counts as a yes to all, so only the lines with their own yes are asked. The handoff names the repairs that no review has read.
- The plan's log row moves from Phase 6.5 to Phase 7, after the reply.
- Scope warning and Dependency approval hold the handoff as before, and both are asked in the one message. Planning now goes on with an unapproved dependency in the plan, with no dependency changed. It used to block the dependent work.

`agents/spec-criteria.md` and its opencode port, `architect-core/SKILL.md`, `_shared/plan-format.md`, `_shared/nvim-jump.md` and `README.md` no longer say that the user signs off the criteria or resolves each decision or open question.

## Evidence

user rule: on 2026-12-25 the user ruled that planning settles the routine questions itself and asks once, at its end. This replaces the decision list with drill-downs of 2026-12-13. A new package, a much larger design and what cannot be undone keep their own yes. The same day the user found the number of questions still too high, and the list of what is asked was cut to the present one. It ships when a trial plan with this text works. The orchestrating session relayed all of it.

home evidence: eight plans of one person on one app. 29 stops held 145 questions. Every recommendation was taken as given, and none was asked back. The plans waited 350 minutes for a reply beside 212 minutes of work.

## Result

- With one message at the end of each plan and the replies at the same moments, about 236 of the 350 waiting minutes would have been saved. This is an estimate from the logs, not a run.
- The sample cannot show a question that should have stayed, because no answer in it differed from the recommendation.
- Two sorters who did not see each other's answers gave the user 51 and 45 of the 145 questions by an earlier wording, and agreed on 127. A later wording left 50. By the two lists each sorter gives the user 19 of those 50, 15 of them the same, and they agree on 42. No plan has more than five, and five of the eight have three or fewer.
- Both sorters would still have asked about personal data kept for good, mail to an address that was taken back, and an open point without any recommendation. The present lists only show these.
- Two readers who did not write the text looked for stops and clashes. In the text without the interview, neither found a question before Phase 7 other than a missing ticket. The clashes both named were reworded, and both read the reworded text again. A few small wording changes came after that and were not read again. Both had asked for a separate yes on each line that cannot be undone, and the text now asks for one.
- `skills/eng-spec` without its templates and scripts goes from 4,054 to 4,221 words, the interview included. What a session holds at once, `SKILL.md` and the largest phase, goes from 1,423 to 1,487 words of the 1,500 allowed.

## Watch

-

## Back-out

Revert the commit.
