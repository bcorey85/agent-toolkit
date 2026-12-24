---
type: "Change"
change_type: "removed"
title: "/code runs the repo's own checks and no script guesses them"
description: "The build phase runs the tests, lint and type checks the repo documents, not a check script that derives commands."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-24T16:43:54-06:00"}
seq: 10
origin: "user"
kind: "user-rule"
components: ["skill/code"]
evidence: ["user rule", "work log"]
watches: []
asked: "2026-12-24: cut this step from the build so one phase costs close to plain Claude"
unmeasured: "No round has run on the leaner build yet; the user ruled the cut."
---

## Change

- `skills/code/SKILL.md`: the phase check call (`code_wait.py check`) is gone. The builder runs the repo's own tests, lint and type checks for what it changed.
- The command-guessing modules stay: the registered hooks `coder_gate.py` and `fork_children.py` import them, and the review loop and the close still run them.

## Evidence

On a real run the check guessed `tsc` for a package with no type check and held the run. Two real runs cost 2 to 3 times plain Claude.

## Result

Not measured yet.

## Watch

-

## Back-out

Revert the commit.
