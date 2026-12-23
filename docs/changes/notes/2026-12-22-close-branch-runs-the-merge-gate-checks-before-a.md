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
proof: ["2026-12-22: the /close-branch run on fix/978-early-landing-checks ran `lane_check.py .` in Step 1 at 00e37cb4 and again before Step 6 at 4e5946fe, from the lane copy because the command is not installed yet. Both printed excluded FAIL naming gates/wait_loop_gate.py and tools/merge_gate.py as files the orchestrating session must read, every other check pass and verify-branch not run. The recap listed both files."]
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
