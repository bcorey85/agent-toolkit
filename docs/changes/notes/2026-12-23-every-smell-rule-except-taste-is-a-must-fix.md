---
type: "Change"
change_type: "changed"
title: "Every smell rule except taste is a must-fix"
description: "Every smell rule except taste is must-fix, and the smell-reviewer owns a second word for a concept the code already names."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-23T19:59:43-06:00"}
seq: 14
origin: "user"
kind: "user-rule"
components: ["agent/smell-reviewer", "agent/domain-language-reviewer"]
evidence: ["user rule"]
watches: []
asked: "2026-12-23: the user ruled that a break of any engineering principle they wrote down is a must-fix, and that a second word for a concept the code already names is one too"
queue: ["1036", "1039"]
---

## Change

- `claude/.claude/skills/_shared/reviewer/packs/smell.md` has no should-fix rule. A rule ID's letter sets its level, so each regraded rule has a new ID:
  - smell:M3 takes in smell:S3, so what dead weight is and what proves it have one home.
  - smell:M4 replaces smell:S4: logic in the wrong module, or one new function doing several jobs. The finding names the module that owns each job.
  - smell:M5 replaces smell:S5: a name that misleads, or a second word for a concept the code already names. The finding cites both sites and shows that they mean the same. A lookalike, a public or persisted name, a word another program owns and an audience label are not second words.
  - smell:M6 is new: a longer route where a plain one does the same job. The finding names the plain version and the cost to a reader.
  - smell:M7 replaces smell:S6 (comments), and smell:M8 replaces code:S3 (unasked files and repeated docs).
  - smell:M9 takes the place of core:S4 in this pack: a break of a written repo rule on naming, layout, structure or comments.
- smell:N keeps taste, names that hide nothing, and a consolidation that would change a public contract.
- `claude/.claude/skills/_shared/reviewer/packs/domain-language.md`: one concept named two ways without a written rule belongs to the smell seat, in repos with and without a glossary. Glossary and plan word breaks stay in this seat at should-fix.
- Cut to pay for the new rules: the repeated lists of the reviewer's duties, the line that most shape problems stop at should-fix, and text that the smell rules or the core already state.
- `claude/.claude/agents/smell-reviewer.md` and `claude/.claude/agents/domain-language-reviewer.md` are rebuilt from their packs.

## Evidence

User rulings, 2026-12-23.

## Result

Not tested yet.

## Watch

-

## Back-out

Revert this change and rebuild the agents with `build_reviewers.py`.
