---
type: "Change"
change_type: "fixed"
title: "The cancel text no longer says fork_children.py stops a review loop"
description: "fork_children.py only lists a code-fork's live children now, so the /code description and the owners list say that."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T17:30:02-06:00"}
seq: 9
origin: "user"
kind: "fix"
components: ["skill/code", "script/fork-children"]
evidence: ["user rule"]
watches: []
test: ""
queue: "395"
---

## Change

- `claude/.claude/skills/code/SKILL.md`: the cancel sentence drops "and stop any review loop". The steps and their order are unchanged.
- `claude/.claude/scripts/CLAUDE.md`: the owners list drops the deleted scripts and names the new homes.

## Evidence

The review loop runs inside the code-fork, so there is no separate loop process to stop.

## Result

A wiring edit: no rule changed, so no meter run. The preamble row in `docs/rule-anchors.md` carries the new hash.

## Watch

-

## Back-out

Revert the commit.
