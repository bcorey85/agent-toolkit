---
type: "Change"
change_type: "fixed"
title: "The close's walk lands in hunk"
description: "The close loads the whole branch into the open hunk window before it posts its walk, so the stops land on committed and staged code."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T07:50:36-06:00"}
seq: 7
origin: "session-report"
kind: "procedure-rule"
components: ["skill/close-branch"]
evidence: ["session report", "real run"]
watches: []
proof: ["2026-12-25: a real session on a small web app (two phases committed, one staged, one open fix) read the new text, called hunk-notes with --base origin/master and posted 7 of 7 stops; the next phase's walk left --base out and posted 4 of 4."]
---

## Change

- `_shared/walk.md`: at a close, the walk's call starts with `hunk-notes --base <base>`. The call then loads the diff from the merge base to the work tree into the open window.
- `_shared/nvim-jump.md`: names `--base`, and says that a note lands on the unstaged changes without it.
- `hunk-notes` itself is in the dotfiles repo (branch `fix/close-walk-in-hunk` there) and lands first. An older `hunk-notes` refuses `--base`, and the walk is then printed in full in the last message, as before.

## Evidence

session report: on the first full run of 2.0.0 for a user, the close posted 0 of 6 stops. The window shows the unstaged changes, and by the close every phase is committed or staged. The call had also cleared the notes of the last phase, whose text is nowhere else.

real run: see `proof`. The same scratch branch without `--base` posts 0 of 4 and, before the change, clears the notes that were there.

## Result

Two sessions, 0.44 USD. The close's walk posted 7 of 7; the phase walk after it went back to the unstaged diff by itself and posted 4 of 4.

## Watch

-

## Back-out

Revert the commit. The new `hunk-notes` still takes the old call.
