---
type: "Change"
change_type: "fixed"
title: "The caller search reads the toolkit it belongs to"
description: "callers.py searches the toolkit checkout it is in, not a fixed older clone in the home folder."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T01:35:18-06:00"}
seq: 4
origin: "session-report"
kind: "fix"
components: ["script/callers"]
evidence: ["real run"]
watches: []
test: ""
---

## Change

`scripts/tools/callers.py`: the default roots are agent-evals, dotfiles without its agent-toolkit submodule, and the toolkit checkout the script is in. `~/agent-toolkit` was a fixed root. With `--repo` or `--staged` the repo now takes the place of that checkout, so the live copy in dotfiles gives no second set of hits.

## Evidence

real run: on the home machine `~/agent-toolkit` is an older clone, so lines that are gone from the toolkit were listed as live callers.

## Result

A search for one script lists the live checkout and no line of the older clone.

## Watch

-

## Back-out

Revert the commit.
