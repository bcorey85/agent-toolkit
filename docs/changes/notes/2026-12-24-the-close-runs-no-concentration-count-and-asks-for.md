---
type: "Change"
change_type: "changed"
title: "The close runs no concentration count and asks for no simplify pass"
description: "The close runs no line-count trigger and never asks for a simplify pass; a person starts one."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-24T16:45:48-06:00"}
seq: 13
origin: "user"
kind: "user-rule"
components: ["skill/close-branch"]
evidence: ["user-rule", "unproven"]
watches: []
asked: "2026-12-24: make the close of a branch cost less time and money with the same review quality"
unmeasured: "No full close has run on the new text; real runs before and after are still to come."
---

## Change

Gone from the close: `concentration.py` and its recap section, the oversized and test fan-out findings, and the `Next:` line that started `/refactor simplify`. The autonomous lane ticks its Close pass with a plain edit, because `plan_edit.py tick` asks for the concentration lines.

## Evidence

Two real runs: the close was more than half of each run.

## Result

The close runs no line-count trigger and never asks for a simplify pass; a person starts one.

## Watch

Review escapes, naming drift and reflect findings on branches closed this way.

## Back-out

Revert the commit that carries this note.
