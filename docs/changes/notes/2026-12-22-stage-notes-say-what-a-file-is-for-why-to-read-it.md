---
type: "Change"
change_type: "changed"
title: "Stage notes say what a file is for, why to read it and what to check"
description: "READ and ESCALATE notes from /stage say what the file is for, why it needs a human read and what to check, and the phase-end Read first list carries them."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T07:56:04-06:00"}
seq: 2
origin: "user"
kind: "procedure-rule"
components: ["skill/stage", "skill/code"]
evidence: ["user report", "live run"]
watches: []
proof: ["2026-12-22: a fresh agent given the new Phase 2 text and the diff of pull request 118 wrote 13 READ notes, and each says what the file is for, why it needs a read and what to check; an agent given the old text wrote 13 one-line summaries of the change."]
queue: "941"
---

## Change

`claude/.claude/skills/stage/SKILL.md` Phase 2 asks for up to three short sentences on each READ and ESCALATE entry: what the file is for and what changed, why it needs a human read, and what to check. A SKIM note says only what changed. `claude/.claude/skills/code/phase-end-block.md` prints those notes in its Read first list in place of bare READ paths, and `stage.mjs` names the Phase 2 note in its closing line. `claude/.claude/skills/_shared/nvim-jump.md` keeps a note to one line unless the calling skill sets its length.

## Evidence

The user said the READ notes in the review pane did not say why a file needs a read or what it does.

## Result

One run per wording, with no coder handoff and no post to the review pane. The diff held no ESCALATE file and no file that only declares types, so those two clauses have no run yet.

## Watch

-

## Back-out

Revert the three skill files and the closing line of `stage.mjs`.
