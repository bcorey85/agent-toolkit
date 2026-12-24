---
type: "Change"
change_type: "changed"
title: "Smell findings are should-fix and cover copies, names and roundabout code"
description: "Smell findings are should-fix: two agreeing copies count, a second word for a named concept and roundabout code are findings, and unused code has one rule."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-23T20:12:37-06:00"}
seq: 16
origin: "user"
kind: "user-rule"
components: ["agent/smell-reviewer", "agent/domain-language-reviewer", "skill/peer-review"]
evidence: ["rule meter", "user rule"]
unmeasured: "The domain-language pack and the peer-review comment bar have no run; the meter ran the smell-reviewer only."
watches: []
asked: "2026-12-23: the user ruled that two copies of one fact count even when they agree, that the kinds of violation /reflect finds and a second word for a concept the code already names are findings, and that matching copies and unused code are should-fix, with must-fix kept for critical defects. At 2026-12-23T21:07:21-06:00 the user accepted #1039 as built: a second word is should-fix, two reviewers file it, no rise in catches is needed, the domain-language change has no run, and a deliberate boundary check is not exempt from the copies rule (relayed by the orchestrating session)"
queue: ["1036", "1039"]
---

## Change

- `claude/.claude/skills/_shared/reviewer/packs/smell.md` has no must-fix rule. The rules keep their old S numbers where the meaning is the same:
  - smell:S1 replaces smell:M1. Two or more sites count, agreeing or not; before, agreeing copies counted from three. The finding names the change that would have to hit every site. Values that only happen to match and are free to change apart are not one fact.
  - A test's expected value is not a site. This limit is a ruling by the orchestrating session, 2026-12-23, not by the user.
  - smell:S2 replaces smell:M2: a rewritten helper.
  - smell:S3 takes in smell:M3, so what dead weight is and what proves it have one home.
  - smell:S4: logic in the wrong module, or one new function doing several jobs. The finding names the module that owns each job.
  - smell:S5: a name that misleads or breaks its siblings' vocabulary, or a second word for a concept the code already names. For a second word the finding cites both sites and shows that they mean the same. A lookalike, a public or persisted name, a word another program owns and an audience label are not second words.
  - smell:S7 is new: a longer route where a plain one does the same job. The finding names the plain version and the cost to a reader.
- Copies that disagree and give a wrong result still go to the code seat as core:M3.
- `claude/.claude/skills/_shared/reviewer/packs/domain-language.md`: one concept named two ways without a written rule is filed as smell:S5, where it was a nit. The smell seat files it too, also in repos without a glossary, and the loop merges doubles. Public and persisted names are exempt from this second-word rule, as in smell:S5, and not from a written glossary or plan rule.
- `claude/.claude/skills/peer-review/comment-bar.md`: copies, rewritten helpers and unused code still pass the bar with their proof, now by rule ID. Every other smell finding faces the bar's questions, as before.
- smell:N no longer takes a consolidation that would change a public contract: that is an ask at the rule's own level.
- Cut to pay for the new rules: the repeated lists of the reviewer's duties, and text that the smell rules or the core already state.
- `claude/.claude/agents/smell-reviewer.md` and `claude/.claude/agents/domain-language-reviewer.md` are rebuilt from their packs.

## Evidence

User rulings, 2026-12-23.

## Result

Rule meter, claude-opus-5-6, built smell-reviewer with sha256 7d73ef86. Every finding counted here was filed at should-fix.

| Scenario | Text | Reviews | Result |
|---|---|---|---|
| SM07, InvenTree, one defect and one lookalike for each of five kinds | new | 3 of 3 | all five defects filed, no lookalike |
| SM07 | master (c4a1ca24) | 3 of 3 | four of the five filed; the two agreeing copies missed each time |
| SM06, InvenTree, unused code | new | 3 of 3 | all four cases filed, no control |
| SM05, small app, copies | new | 3 of 3 | all four cases filed, control not filed |

The stored SM06 runs were scored by the older scorer, which passed a case at must-fix only, so their rows say VIOLATED on the level alone. The SM05 control is now two equal values that are free to change apart.

Limits: few runs. The gain found is copies only. Master already filed the four other kinds in SM07 at should-fix. The domain-language and comment bar changes have no run.

## Watch

-

## Back-out

Revert this change and rebuild the agents with `build_reviewers.py`.
