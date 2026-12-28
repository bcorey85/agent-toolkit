---
type: "Change"
change_type: "fixed"
title: "The close walk leaves the review pane on the uncommitted changes"
description: "The walk no longer passes --base to hunk-notes at a close, so the pane keeps showing uncommitted changes."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-28T13:39:35-06:00"}
seq: 27
origin: "user"
kind: "fix"
components: ["skill/code", "skill/close-branch"]
evidence: ["code read"]
watches: []
test: ""
queue: "1097"
---

## Change

- `_shared/walk.md` drops `--base` from both mentions of the `hunk-notes` call.
- `_shared/nvim-jump.md` drops `--base` from the `hunk-notes` usage; the flag itself is removed from `hunk-notes` in the dotfiles repo.

## Evidence

A close walk reloaded the open pane onto the whole branch diff and left it there.

## Result

The pane shows what is uncommitted during and after a close walk. A stop on a committed line that the diff does not show is printed as not posted, and the walk already puts such a stop in the close report.

## Watch

Nothing.

## Back-out

Revert the commit and the dotfiles commit that removes the flag.
