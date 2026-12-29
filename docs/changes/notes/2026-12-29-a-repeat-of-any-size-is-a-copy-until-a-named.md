---
type: "Change"
change_type: "changed"
title: "A repeat of any size is a copy until a named change proves otherwise"
description: "A repeated piece of any size counts as a copy, in test code too, for the planner, the builder, the structure reviewer and /refactor. Two stay apart only with a change someone can name that must reach one and not the other. The builder moves the older places too, up to 5 files, and uses the repo's own word for each thing."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-29T07:55:00-06:00"}
seq: 2
origin: "user"
kind: "user-rule"
components: ["agent/coder", "skill/coder-core", "skill/code", "agent/smell-reviewer", "skill/refactor", "agent/architect", "skill/eng-spec"]
evidence: ["user rule", "controlled replay"]
watches: []
asked: "2026-12-29: the user ruled that a repeated block of any size counts as a copy until it is shown not to be one, and that repeats and second names are to be solved where code is planned and built"
unmeasured: "Its effect on a finished build, and how much longer the structure reviewer's list gets. The builder test is separate from this change."
queue: "1102"
---

## Change

- **The rule (user, 2026-12-29).** A repeat counts as a copy at any size, and whoever keeps two has to prove it. The one proof is a change that can be named and that must reach one place and not the other. Without it the two become one. The proof covers only the lines that differ, and the rest of the block still becomes one. It stands in `skills/_shared/rules/copies.md`. The floor of 8 lines is gone, and test helpers, factories and setup steps count as sites.
- **The builder and the structure reviewer read that one file**, so both changed. The reviewer's list grows by blocks under 8 lines and by pieces that do the same job in other words. Its separate line for test code is gone, because the one rule covers it.
- These lines said something else and are gone:
  - `skills/_shared/reviewer/packs/smell.md`: the line that passed over three similar lines and a repeated two-line guard, the demand to show the change that would hit every site, and the limit to "substantive" blocks in the search for older pieces.
  - `skills/architect-core/SKILL.md`, Reuse Map: shared steps of two lines or less counted as nothing shared.
  - `skills/eng-spec/templates/dead-code-and-copies.md`: a rule written twice was a gap only when a change to one had to be made in the other.
  - `skills/refactor/scripts/refactor_flow.py`: two prompts that pointed to the line on similar code, and "a pair shown is not proof of a copy".
- `skills/_shared/rules/repeat-reach.md` is new and fills `agents/coder.md`. For a repeat between the change and older code the builder lists every place that does the same job. It uses a piece that older code already has. When a piece has to be made, it moves every place when that takes 5 files or fewer. Above 5 it moves none outside the branch and holds the repeat for one question to the user.
- `skills/code/SKILL.md` points to that rule in place of its own wording. The stop after a phase lists each repeat above 5 files and does not ask. The stop of the last phase asks once for all of them: move them here, or in a cleanup branch. The phase also looks up each new word.
- `agents/coder.md`, names: one thing has one word in code, tests, stored values, messages and docs, the one the repo already uses.
- `skills/coder-core/SKILL.md` opens with the purpose: what the ticket asks, in code that the next developer can read and change safely. Code with one rule in two places, or two names for one thing, is not done. The file is at its word limit, so other lines in it got shorter by as many words. The rules in them are the same.

## Evidence

The user's rulings. Shown a near copy side by side, a reviewer named 38 of 39 with a plain rule that a second version is a defect, and 3 of 39 with the old text, which told it to pass over blocks under 8 lines and small repeats. That test used an earlier wording of the new rule.

In a step by step read of one trial close, 12 of the 34 repeats and names it left had been seen and left apart, often because a change was named for a whole block in which one line differed.

## Result

Not measured.

## Watch

-

## Back-out

Revert the commit.
