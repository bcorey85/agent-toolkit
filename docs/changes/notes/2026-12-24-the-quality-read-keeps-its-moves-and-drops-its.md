---
type: "Change"
change_type: "removed"
title: "The quality read keeps its moves and drops its record file"
description: "The builder still reviews each phase's diff, and writes no quality-read record."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-24T16:48:12-06:00"}
seq: 12
origin: "user"
kind: "user-rule"
components: ["skill/code", "skill/coder-core"]
evidence: ["user rule", "work log"]
watches: []
asked: "2026-12-24: cut this step from the build so one phase costs close to plain Claude"
unmeasured: "No round has run on the leaner build yet; the user ruled the cut."
---

## Change

- `skills/coder-core/quality-read.md`: the `Record` form and its run-folder file are gone. The eleven moves stay, and what stays open goes into the stop.
- A failure that looks older than the change is named in the stop only.
- `/close-branch` reads `quality-read.md` when it exists; it no longer will.

## Evidence

The review of each phase found real bugs, so it stays. On two real runs the record file was a toolkit step that did nothing else.

## Result

Not measured yet.

## Watch

-

## Back-out

Revert the commit.
