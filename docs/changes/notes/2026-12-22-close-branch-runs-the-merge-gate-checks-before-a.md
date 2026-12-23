---
type: "Change"
change_type: "changed"
title: "Close-branch runs the merge gate checks before a lane reports done"
description: "/close-branch Step 1 runs lane_check.py on a branch that merge_gate.py lands, so a refusal is fixed inside the lane."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T20:58:23-06:00"}
seq: 12
origin: "hillclimb"
kind: "procedure-rule"
components: ["skill/close-branch"]
evidence: ["census"]
watches: []
proof: ["2026-12-22: lane_check.py run on this lane from its own copy"]
queue: "978"
---

## Change

`claude/.claude/skills/close-branch/SKILL.md` Step 1 runs `tools/lane_check.py` when the repo's CLAUDE.md or the lane brief says `merge_gate.py` lands the branch, and again before Step 6 if the branch changed. A `settled` failure is an ask, any other failure except `excluded` is a blocking finding, and the recap lists the `excluded` files.

## Evidence

census: four landings were refused at the merge gate for reasons a lane could have fixed before it reported done, and each cost a rework and a new run.

## Result

The proof run shows the step on this branch.

## Watch

-

## Back-out

Remove the paragraph at the end of Step 1.
