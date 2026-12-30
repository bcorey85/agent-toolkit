---
type: "Change"
change_type: "changed"
title: "Five skills say the same in fewer words, and the word ceiling comes down"
description: "Reasons, repeats and headings that give no order are out of /glossary, /list, /todos, /hillclimb and /drive. Every order, limit and exception stays. The ceiling on hand-written rule texts goes from 70,806 to 70,699 words, with the new lines of /peer-review counted in."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-30T10:16:47-06:00"}
seq: 5
origin: "session-report"
kind: "fix"
components: ["skill/glossary", "skill/list", "skill/todos", "skill/hillclimb", "skill/drive"]
evidence: ["code read"]
watches: []
unmeasured: "No session has run on the new texts and the rule meter did not run. None of these texts loads every turn. The sentences were compared one by one with the old ones."
searched: {"by": "the session that checked the cuts, which did not write them, with rg over the rule texts for the entry format, the area of unify, the sources of the lists and the terms of toolkit-writing", "others": ["skills/toolkit-writing/SKILL.md stays: it is the home of the terms that hillclimb now points to", "skills/_shared/plan-format.md stays: it owns the form of a word ruling, and unify still points to it"]}
---

## Change

- `claude/.claude/skills/glossary/SKILL.md`: the four lines on the form of an entry are shorter. The entry test for verbs, the source without a line number, `(unconfirmed)` and the limits of `Avoid:` stay.
- `claude/.claude/skills/glossary/unify.md`: the opening no longer repeats what `SKILL.md` says of this mode. The first bullet of step 5 is shorter.
- `claude/.claude/skills/list/SKILL.md` and `claude/.claude/skills/todos/SKILL.md`: the sentences on what the output is for are gone. The sources, order, form and caps stay.
- `claude/.claude/skills/hillclimb/SKILL.md`: the list of terms is gone. The skill it loads first defines them.
- `claude/.claude/skills/drive/SKILL.md`: step 1 is shorter.
- `tests/test_quality.py`: `MAX_RULE_TEXT_WORDS` is 70,699, the count with the lines that /peer-review gets in the same pull request.

## Evidence

Each changed sentence was read against the old one for a lost order, limit or exception. A cut that might lose one is not in this change.

## Result

191 fewer words. No behavior should change. Not measured.

## Watch

Nothing.

## Back-out

Revert the commit.
