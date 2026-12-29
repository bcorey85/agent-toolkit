---
type: "Change"
change_type: "changed"
title: "Go commits the phase and starts the next"
description: "At a phase stop, \"go\" commits the phase and starts the next one. Before, that took a longer phrase, and \"go\" alone never committed."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-28T20:45:11-06:00"}
seq: 32
origin: "user"
kind: "user-rule"
components: ["skill/code"]
evidence: ["user rule"]
watches: []
asked: "2026-12-28: the longer phrase at each phase stop is tiring to type; one word must do"
unmeasured: "A wording rule the user sets. No bench."
queue: "none"
---

## Change

- `code/SKILL.md` § Commits, § Phase end and the reply rule: "go" is the permission to commit the reviewed phase, and it starts the next one. The stop's last line asks for that word alone.
- Unchanged: the review notes go first, only the reviewed change is staged, and other staged work stops the commit. A phase the user committed is not committed again. Nothing is committed without a reply.
- `README.md` says the same.

## Evidence

- The user's rule.

## Result

Not measured.

## Watch

-

## Back-out

Revert the commit.
