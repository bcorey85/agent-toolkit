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
proof: ["2026-12-22: a fresh agent given the new Phase 2 text and the diff of pull request 118 wrote 13 READ notes, and each says what the file is for, why it needs a read and what to check; an agent given the old text wrote 13 one-line summaries of the change.", "2026-12-22: two fresh agents given the final Phase 2 text wrote notes on made-up diffs; each ESCALATE note covered the row's reason, and each file that only declares types was named as such with the file that uses it, in the ESCALATE, READ and SKIM tiers."]
asked: "2026-12-22T13:50:00Z: the user picked the /stage note wording (#941) and the repo name fix (#945) to do, from a list that described each one"
queue: "941"
---

## Change

`claude/.claude/skills/stage/SKILL.md` Phase 2 asks for up to three short sentences on each READ and ESCALATE entry: what the file is for and what changed, why it needs a human read, and what to check. A SKIM note says only what changed. In every tier, the note of a file that only declares types says so and names what uses it. `claude/.claude/skills/code/phase-end-block.md` prints those notes in its Read first list in place of bare READ paths, and `stage.mjs` names the Phase 2 note in its closing line. `claude/.claude/skills/_shared/nvim-jump.md` keeps a note to one line unless the calling skill sets its length.

## Evidence

The user said the READ notes in the review pane did not say why a file needs a read or what it does.

## Result

One run per wording on pull request 118, then two runs of the final wording on made-up diffs, since no file in this repo's history only declares types. No run had a coder handoff or posted to the review pane.

## Watch

-

## Back-out

Revert the three skill files and the closing line of `stage.mjs`.
