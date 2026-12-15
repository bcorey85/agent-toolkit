---
type: "Change"
change_type: "fixed"
title: "Reuse a green suite run past commits outside the push paths"
description: "When suite.yml did not run on HEAD, a green branch run with identical suite inputs can cover it."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-14T21:48:10-06:00"}
seq: 5
origin: "session-report"
kind: "fix"
components: ["agent/review-loop"]
evidence: ["census"]
watches: []
test: ""
queue: "665"
---

## Change

Recognize the agent-evals suite.yml push filter. Compare the paths it covers before accepting a branch run. An unrecognized workflow retains notes-only matching.

## Evidence

A workflow or plan-only commit could leave a reviewed branch with no new suite run and no way to credit the preceding green run.

## Result

A CLI replay using the actual suite.yml accepted a green run after another workflow changed, refused the same run after a nested bin file changed, and refused a newer failed HEAD run.

## Watch

-

## Back-out

Revert the branch matching change in ci_run.py.
