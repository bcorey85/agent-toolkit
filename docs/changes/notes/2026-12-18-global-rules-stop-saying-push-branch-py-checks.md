---
type: "Change"
change_type: "fixed"
title: "Global rules stop saying push_branch.py checks review credit"
description: "The global CLAUDE.md push line no longer says push_branch.py checks review credit, which it does not do."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-18T20:14:38-06:00"}
seq: 3
origin: "session-report"
kind: "fix"
components: ["rule/claude-md"]
evidence: ["census"]
watches: []
test: ""
asked: "2026-12-18T20:13-06:00: The user approved deleting checks review credit and from global CLAUDE.md:11 and closing #792."
queue: ["790", "792"]
---

## Change

In `claude/.claude/CLAUDE.md` Safety Rails, the push sentence now reads that `push_branch.py` pulls first, then pushes. The words "checks review credit and" are gone. The user ruled the edit yes on 2026-12-18. The autostash deny message in `claude/.claude/scripts/gates/git_discipline_gate.py` made the same claim; it now says the script pulls with no stash and pushes, and `tests/scripts/test_git_discipline_gate.py` expects that text. No check logic changed.

## Evidence

`claude/.claude/scripts/CLAUDE.md` lists `tools/push_branch.py` as a push primitive that "does not check or remind about review credit", and the script has no credit check. The global line told every session the opposite.

## Result

The global push line and the gate's deny message match what the script does.

## Watch

-

## Back-out

Restore the three words.
