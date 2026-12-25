---
type: "Change"
change_type: "changed"
title: "The walk is written once, in the hunk notes"
description: "A phase stop no longer repeats the walk in the stop file and the reply; the reply lists each stop on one line."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T18:28:39-06:00"}
seq: 23
origin: "work-count"
kind: "user-rule"
components: ["skill/code", "skill/close-branch"]
evidence: ["user rule", "work log"]
watches: []
asked: "2026-12-24: approved the full walk in hunk only, with one line per stop in the reply and in full what hunk could not show"
unmeasured: "No phase has ended with the new text yet."
---

## Change

- `_shared/walk.md`: the walk's text goes in one `hunk-notes` call, given in place, and nowhere else. The phase's stop and the close's last message list each stop on one line. A stop hunk did not post goes in the reply in full.
- `_shared/nvim-jump.md`: shorter, and no longer read for a walk.
- `skills/code/SKILL.md`: the tick, the stop file and the walk go out in one message. The second pointer to the walk is gone.

## Evidence

In one costed run on Actual every phase end took three calls and wrote the walk three times: in the stop file, in the notes and in the reply. That cost $1.10 over the build.

## Result

Expected $0.30 to $0.50 and 1 to 2 minutes per run. No script added.

## Watch

-

## Back-out

Revert the commit.
