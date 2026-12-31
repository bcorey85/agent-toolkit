---
type: "Change"
change_type: "changed"
title: "The breakdown page shows each decision in a few lines of code"
description: "A headline says the decision, a few lines of code show it, and bullets name only what the user might object to. What agents alone need moves to breakdown-notes.md. The head is a fixed set, and the message that the page is ready carries no ask, no pick and no side effect."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-31T16:33:30-06:00"}
seq: 6
origin: "user"
kind: "user-rule"
components: ["skill/eng-spec", "skill/architect-core", "skill/code", "agent/phase-look-reviewer", "agent/plan-verifier", "script/phase-look", "script/plan-check"]
evidence: ["user rule"]
watches: []
proof: []
asked: "2026-12-31: on the first real page the session said that the page is ready and then put three asks and a side effect in the chat, though the asks stood on the page already. Later that day: headlines that say the decision, a head without the commit and with what changes today, database, packages and the riskiest step, and no call that decides nothing. Then, on a whole sample page: code in place of fragments, groups by subject, build steps without code, an example of what people see"
unmeasured: "Whether a session keeps to it. No page has been written from these words."
searched: {"by": "rg over eng-spec, architect-core and lane-brief for the page, its message, its labels and who reads it", "others": ["skills/_shared/lane-brief.md stays: the answer to the page still comes in the lane's own pane", "skills/eng-spec/SKILL.md stays: it says what only the user rules on, and the page is where they do", "skills/code/page-look.md stays: it adds to the page in the page's own form", "agents/plan-reviewer.md stays: it reads names, homes and order, which the page still has"]}
queue: "1152"
---

## Change

- **Each thing on the page** is a headline that says the decision, a sentence or two on why where the code does not show it, about 10 lines of code with each piece's path as the first comment line, and bullets for what the user might object to. Fix first shows today, then after. Build steps are bullets alone.
- **New things** stand in groups by subject, and a short example of what people will see stands under Result.
- **`breakdown-notes.md`**, new, beside the page: closest, used by, not called and files, under the same headlines. `plan_check.py` looks for the closest piece there, or for `today` on the page; `phase_look.py` hands both files to the reader. A page in the form of v2.27.0 still passes.
- **Code on the page** rules names, homes and the rule shown, never how a body is written: `code/SKILL.md` and `phase-look-reviewer.md` say so, and `plan-verifier.md` checks place, name and rule.
- **The head** is a fixed set: ticket, size, waits for you, changes today, database, packages, riskiest, status. The commit is gone: `02-research.md` has it. A side effect that people would notice stands under changes today alone.
- **Your call:** first what only the user can rule, then the choices of shape. With nothing to decide there is no call.
- **`5a-breakdown.md` 12g:** the message says that the page is ready, where it is and which key opens it. Nothing else.

Files: `claude/.claude/skills/eng-spec/phases/5a-breakdown.md`, `claude/.claude/skills/architect-core/SKILL.md`, `claude/.claude/skills/code/SKILL.md`, `claude/.claude/agents/phase-look-reviewer.md`, `claude/.claude/agents/plan-verifier.md`.

## Evidence

The user, 2026-12-31, on the first page of a real ticket and on a whole sample in the new form.

## Result

Not run: no page has been written from these words.

## Watch

The next page's message: does it hold an ask?

## Back-out

Revert the commit.
