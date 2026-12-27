---
type: "Change"
change_type: "changed"
title: "The close's walk sits in the code too"
description: "The walk at the end of a branch uses the same temporary numbered comments as a phase stop, in place of notes in hunk. The close removes them before it edits, stages, commits or cleans up."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-27T18:05:00-06:00"}
seq: 3
origin: "user"
kind: "user-rule"
components: ["skill/close-branch", "skill/reflect", "skill/glossary"]
evidence: ["user rule", "home evidence"]
watches: []
asked: "2026-12-27: after one ticket with numbered comments at the phase stops and hunk notes at the close, the user finds the comments easier to follow"
unmeasured: "No close has run with it yet. The local exercise covers the scripts, not a session."
---

## Change

`_shared/walk.md` gives one way to add a walk, for a phase and for a close. At a close the comments go in after the credit, so the credited tree holds none. `close-branch` Step 7 runs `clear-review-notes` before any edit, staging, commit or cleanup. Deletions and files that take no comment keep their note in hunk. `/reflect` and `/glossary drift`, which a person often runs between the close's last message and the commit, skip the comment lines.

## Evidence

User rule, after the comparison that the change of 2026-12-26 set up. Local exercise in a throwaway repo: the snapshot of the tree after `clear-review-notes` equals the one before the walk, also when the notes had been staged and the reviewed changes were staged again.

## Result

One walk format in place of two. The existing commit gate and the branch sweep already refuse a leftover comment.

## Watch

The first close that uses it: does the tree still match after the notes are removed, and does an editor that was open during the read put them back.

## Back-out

Restore the close line of `walk.md` and the `Walk:` row, and drop the sentence at the head of Step 7.
