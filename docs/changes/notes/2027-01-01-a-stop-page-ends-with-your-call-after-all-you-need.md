---
type: "Change"
change_type: "changed"
title: "A stop page ends with your call, after all you need to decide it"
description: "A stop or close page runs from understanding to checking, doubts, what comes next, and last the user's checks and choices."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2027-01-01T23:29:02-06:00"}
seq: 9
origin: "user"
kind: "user-rule"
components: ["skill/code", "skill/close-branch"]
evidence: ["user rule"]
watches: []
asked: "2027-01-01T23:29-06:00: found the choices oddly placed in the middle of the page, and approved the new order after seeing it listed"
proof: ["2027-01-01: a real stop page of a finished phase, where the choices stood before the sections that explain them, led to the ask"]
searched: {"by": "a fresh agent read the skills, agents, scripts, README and docs for the order of the sections and for a script that depends on it; no script does", "others": ["claude/.claude/skills/_shared/rules/repeat-reach.md stays: the coder reads it while building and never reads the close", "claude/.claude/skills/_shared/rules/who-rules.md stays: it sends code the branch has no part in to Tradeoff decisions", "claude/.claude/skills/code/SKILL.md stays: Tradeoff decisions rules defects, not the two lists", "claude/.claude/skills/_shared/reviewer/copies-and-names.md stays: it grades an item, the close gives it its end", "README.md joined: it still said that the next problem ends the stop page"]}
queue: "1163"
---

## Change

`claude/.claude/skills/code/SKILL.md`: the page runs WHY, WHAT WE DID, WHERE IT FITS, RESULTS, BUILT AS YOU SIGNED, NOT ON YOUR PAGE, DECIDED FOR YOU, OPEN PROBLEMS, NOT PROVEN YET, WORTH LEARNING, NEXT, YOUR CALL. In YOUR CALL the checks by hand come before the choices. Five instructions are shorter, with the same content. `claude/.claude/skills/close-branch/SKILL.md` takes its page from there, so it has the same order; four of its sentences are shorter.

## Evidence

The user's ruling, 2027-01-01.

## Result

No run was made with the new order.

## Watch

Does the user still miss something when they reach the choices?

## Back-out

Revert the commit.
