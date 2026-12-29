---
type: "Change"
change_type: "changed"
title: "A green CI run counts before an install command"
description: "The global rule on install commands asks for a green full run and lint, and accepts the repo's CI run where CI runs the suite. Before, it told every session to run the whole suite itself, while the lane brief, the close and the review loop said to leave it to CI."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-29T13:30:27-06:00"}
seq: 8
origin: "user"
kind: "user-rule"
components: ["rule/claude-md"]
evidence: ["user rule"]
watches: []
asked: "2026-12-29: the user agreed that a green CI run counts before an install command, where the repo's CI runs the full suite"
unmeasured: "No session has run on the new line. It is the user's ruling on two texts that disagreed, not a result."
queue: "1111"
---

## Change

Before an install command, `CLAUDE.md` now asks for a green full run and lint of the files it installs, CI's where the repo's CI runs the suite.

## Evidence

Three readers found on 2026-12-29 that the old line contradicted the lane brief, the close and the review loop. The user ruled the same day.

## Result

Not measured.

## Watch

-

## Back-out

Revert the commit.
