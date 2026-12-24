---
type: "Change"
change_type: "changed"
title: "The close walks the change in hunk with stops the session picks"
description: "The close picks 5 to 8 stops itself and walks them in hunk, without sorting files."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-24T16:45:56-06:00"}
seq: 14
origin: "user"
kind: "user-rule"
components: ["skill/close-branch"]
evidence: ["user-rule", "unproven"]
watches: []
asked: "2026-12-24: make the close of a branch cost less time and money with the same review quality"
unmeasured: "No full close has run on the new text; real runs before and after are still to come."
---

## Change

Gone from the close: the `stage.mjs` run, which sorted files and staged the mechanical ones, and its still-unstaged list. The session picks 5 to 8 stops, starts where the change starts, says at each what, why and what to question, and names the files to skip in one line. `/stage` keeps its script.

## Evidence

Two real runs: the close was more than half of each run.

## Result

The close picks 5 to 8 stops itself and walks them in hunk, without sorting files.

## Watch

Review escapes, naming drift and reflect findings on branches closed this way.

## Back-out

Revert the commit that carries this note.
