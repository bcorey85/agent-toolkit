---
type: "Change"
change_type: "fixed"
title: "The close walk leaves the review pane on the uncommitted changes"
description: "At a close the review pane stays on the uncommitted changes, and switches to the branch diff once the tree is clean."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-28T13:39:35-06:00"}
seq: 27
origin: "user"
kind: "fix"
components: ["skill/close-branch"]
evidence: ["code read"]
watches: []
test: ""
queue: "1097"
---

## Change

- `_shared/walk.md`: the walk's `hunk-notes` call at a close has no `--base`.
- `close-branch/SKILL.md` Step 7: after the final commit, with `git status` clean, one `hunk-notes --base <base>` call with the walk's stops at their committed lines. It never blocks the close.

## Evidence

A close walk reloaded the open pane onto the whole branch diff while the last changes were still uncommitted, so they could not be seen apart.

## Result

Not measured. No close has run with the new step, and the rule meter has not run on it.

## Watch

Nothing.

## Back-out

Revert the commit.
