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
evidence: ["user rule"]
watches: []
asked: "2026-12-27: the user ruled that a ticket never dictates code and holds functional criteria only, and said yes to changing the ticket skill and the planning skill for it"
unmeasured: "Tried once each on three ticket requests and two real tickets, by the author. No bench and no rule-meter run: the meter cannot grade a whole ticket or a planning brief. Whether fewer second names reach a plan is not known."
---

## Change

- `create-ticket/SKILL.md` opens with **Behavior only, in every section**. A ticket says what a person or another system can observe. Names that outsiders depend on and outside services the user asks for count as behavior. A request that names code becomes the behavior behind it, with a question when that is unclear. Work on the code itself, such as an upgrade, names its goal once.
- The skill no longer asks for real file names or `path:line`. `## Technical Notes` is now `## Notes` and holds what happens today, rejected behavior and the long reason. A stakeholder's quote stays exact and gets a bullet with the behavior.
- `eng-spec/phases/4-explore.md`: the architect is told that only the ticket's behavior binds. A line that dictates code comes back as the decision point `<line> → <behavior behind it>`, and names come from the glossary and the code. Such a line is marked ⚠ unless the choice also meets it as written, so the user sees both versions in the one ask for changed promises.
- To make room in the planning budget, words that said nothing new are gone from `2-research.md`, `3-scope.md` and `4-explore.md`. No step changed.

## Evidence

user rule: the user, on hearing that most second names in plans already stand in the ticket or in the decisions made from it.

## Result

Not measured, tried once each:

- Three requests that named a function, a library, a table or a wrapper gave three drafts without any of them in the work or the acceptance. The upgrade named its goal once.
- Two real tickets went through the new planning text. The architect restated five lines of one and three of the other, and kept a line that was behavior already as written.

## Watch

On the next real tickets that name code: does the plan's ask show the ticket's line beside the behavior, and does the user take the restated line?

## Back-out

Revert the commit.
