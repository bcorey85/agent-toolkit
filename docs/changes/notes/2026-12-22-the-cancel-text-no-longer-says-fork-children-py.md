---
type: "Change"
change_type: "fixed"
title: "The cancel text no longer says fork_children.py stops a review loop"
description: "The /code description, the run-notes line and three files that said coder packet now match what runs: fork_children.py lists a code-fork's live agents and its PreToolUse hook still blocks a TaskStop once while one runs, and the coder prompt is built from prose."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T17:30:02-06:00"}
seq: 9
origin: "user"
kind: "fix"
components: ["skill/code", "script/fork-children"]
evidence: ["user rule"]
watches: []
test: ""
asked: "2026-12-22T17:09:12-06:00: the user said yes to deleting the old review scripts now, ending the two-week watch early"
queue: "395"
---

## Change

- `claude/.claude/skills/code/SKILL.md`: the cancel sentence drops "and stop any review loop". The steps and their order are unchanged.
- `claude/.claude/skills/code/SKILL.md` **Run notes.**: the two sentences about the deleted `coder_packet.py` become one: copy the notes' exact text into every coder prompt.
- `claude/.claude/agents/code-fork.md`, `claude/.claude/skills/_shared/plan-format.md` and `claude/.claude/skills/coder-core/SKILL.md`: "coder packet" becomes the coder prompt or its reading list.
- `claude/.claude/scripts/CLAUDE.md`: the owners list drops the deleted scripts and names the new homes.

## Evidence

The review loop runs inside the code-fork, so there is no separate loop process to stop. No step of /code ran `coder_packet.py`; step 3 already puts the run notes in the prompt.

## Result

A wiring edit: no rule changed, so no meter run. The rows in `docs/rule-anchors.md` carry the new hashes.

## Watch

-

## Back-out

Revert the commit.
