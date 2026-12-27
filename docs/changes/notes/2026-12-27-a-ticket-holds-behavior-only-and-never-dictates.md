---
type: "Change"
change_type: "changed"
title: "A ticket holds behavior only and never dictates code"
description: "A ticket holds only behavior: /create-ticket writes no files, internal names, tables, libraries or designs, and /eng-spec takes such a line in a ticket as a decision to restate, not as a requirement."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-27T16:53:24-06:00"}
seq: 2
origin: "user"
kind: "user-rule"
components: ["skill/create-ticket", "skill/eng-spec"]
evidence: ["user rule", "bench run"]
watches: []
asked: "2026-12-27: the user ruled that a ticket never dictates code and holds functional criteria only, and said yes to changing the ticket skill and the planning skill for it"
unmeasured: "On and off by hand, not by the rule meter, which cannot grade a whole ticket or a planning brief. One run a request, on one app, counted by the author and a word search. Not known: whether fewer second names reach a plan, and how the user takes the restated lines."
---

## Change

- `claude/.claude/skills/create-ticket/SKILL.md` opens with **Behavior only, in every section**. A ticket says what a person or another system can observe. Names that outsiders depend on and outside services the user asks for count as behavior. A request that names code becomes the behavior behind it, with a question when that is unclear. Work on the code itself, such as an upgrade, names its goal once.
- The skill no longer asks for real file names or `path:line`. `## Technical Notes` is now `## Notes` and holds what happens today, rejected behavior and the long reason. A stakeholder's quote that names code stays out, and the ticket gets the behavior. The report to the user says in one line what is left for the plan to decide.
- `claude/.claude/skills/eng-spec/phases/4-explore.md`: the architect is told that only the ticket's behavior binds. A line that dictates code comes back as the decision point `<line> → <behavior behind it>`, and names come from the glossary and the code. Such a line is marked ⚠ unless the choice also meets it as written, so the user sees both versions in the one ask for changed promises.
- To make room in the planning budget, words that said nothing new are gone from `claude/.claude/skills/eng-spec/phases/2-research.md`, `claude/.claude/skills/eng-spec/phases/3-scope.md` and `4-explore.md`. No step changed.

## Evidence

user rule: the user, on hearing that most second names in plans already stand in the ticket or in the decisions made from it. bench run: fresh sessions drafted tickets and planning briefs with the old and the new text, one run each.

## Result

Counted by hand, not on the rule meter:

| | Rule on | Rule off |
| --- | --- | --- |
| Ticket drafts with no code named outside the questions, 7 requests | 7/7 | 0/7 |
| Lines of two real tickets that name code and come back as the behavior behind them | 8/8 | 0/8 |

- Six of the seven requests named files, functions or tables. The seventh named none, and the old text added them itself.
- This is the second wording of the ticket skill. The first had 1 clean draft of 5, because it copied the request word for word into the notes. Two of the seven requests were new for the second wording.
- The eight lines are the ones that the run with the new text marked. The old text plans around most of them, but never says what behavior stands behind the line.
- A command and its option count as a name that outsiders use.

## Watch

On the next real tickets that name code: does the plan's ask show the ticket's line beside the behavior, and does the user take the restated line?

## Back-out

Revert the commit.
