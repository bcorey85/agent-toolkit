---
type: "Change"
change_type: "fixed"
title: "Track keybindings and the dredge themes"
description: "The toolkit repo now holds the Claude Code keybindings and both dredge themes, which the split from dotfiles left out."
generated: {"by": "claude/claude-opus-5-5", "at": "2026-12-14T10:10:00-06:00"}
seq: 1
origin: "session-report"
kind: "fix"
components: ["config/claude"]
evidence: ["git ls-tree of the pre-split dotfiles master"]
watches: []
test: ""
queue: ""
---

## Change

Add `claude/.claude/keybindings.json`, `claude/.claude/themes/dredge.json` and `claude/.claude/themes/dredge-light.json`. The `.gitignore` already un-ignores all three.

## Evidence

Dotfiles tracked all three files before the split. After `install/toolkit-migrate` moved them into the submodule, they showed as untracked, so a fresh clone got none of them.

## Result

The three files are tracked with the same content the live machine uses. No script or rule changes.

## Watch

None: config files only.

## Back-out

Revert the commit; the files stay on disk as untracked.
