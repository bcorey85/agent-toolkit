---
type: "Change"
change_type: "changed"
title: "The breakdown page holds every ask, and its headlines say the decision"
description: "The message that the page is ready carries no ask, no pick and no side effect. Your call starts with what only the user can rule. A headline says the decision, not its topic, and the head has a fixed set of lines."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-31T16:33:30-06:00"}
seq: 6
origin: "user"
kind: "user-rule"
components: ["skill/eng-spec", "skill/architect-core"]
evidence: ["user rule"]
watches: []
proof: ["none run: the next breakdown page is the first reading"]
asked: "2026-12-31: on the first real page the session said that the page is ready and then put three asks and a side effect in the chat, though the asks stood on the page already. Later that day: headlines that say the decision, a head without the commit and with what changes today, database, packages and the riskiest step, and no call that decides nothing"
unmeasured: "Whether a session keeps to it. No page has been written from these words."
searched: {"by": "rg over eng-spec, architect-core and lane-brief for the page, its message and Your call", "others": ["skills/_shared/lane-brief.md stays: the answer to the page still comes in the lane's own pane", "skills/eng-spec/SKILL.md stays: it says what only the user rules on, and the page is where they do"]}
queue: "1152"
---

## Change

- **`5a-breakdown.md` 12g:** the message says that the page is ready, where it is and which key opens it. Nothing else.
- **`architect-core` § Breakdown page, Your call:** first a ticket line read otherwise, a new dependency and new glossary words, then the choices of shape.
- **Headlines** say the decision, so that the headlines alone can be judged; under Fix first, what changes. The plan and the build steps repeat them word for word, as before.
- **The head** is a fixed set: ticket, size, waits for you, changes today, database, packages, riskiest, status. The commit is gone: `02-research.md` has it. A side effect that people would notice has its home under changes today.
- **A call** has something to decide.

Files: `claude/.claude/skills/eng-spec/phases/5a-breakdown.md`, `claude/.claude/skills/architect-core/SKILL.md`.

## Evidence

The user, 2026-12-31, on the first page of a real ticket.

## Result

Not run.

## Watch

The next page's message: does it hold an ask?

## Back-out

Revert the commit.
