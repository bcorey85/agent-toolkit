---
type: "Change"
change_type: "changed"
title: "The code reviewer asks who must not learn of a record"
description: "One access question makes the reviewer follow every path to a changed record and every field on it, inherited ones too."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T17:20:00-06:00"}
seq: 21
origin: "bench"
kind: "user-rule"
components: ["agent/code-reviewer"]
evidence: ["user rule", "bench"]
watches: []
asked: "2026-12-24: the user accepted that 2.0.0 ships this change without proof, and that work on the flow goes on after it; earlier that day they asked to test the next improvements of the review"
unmeasured: "The last sentence, that older openings are a note, was not in the tested question."
---

## Change

`reviewer/packs/code.md` Step 4 gets one access question. `skills/code/SKILL.md` runs the word and change-file scripts only where they can find something, stops after a closing phase too, and leaves wide runs to CI.

## Evidence

Eight runs of the code reviewer on two trees with the same leak: 0 of 4 found it without the question, 4 of 4 with it. No false claim on three trees without the leak. Record: agent-evals `proposals/2026-12-24-multi-app-trial-how-to-repeat-it.md`.

## Result

One leak in one app. About 14% more tokens per review.

## Watch

-

## Back-out

Revert the commit.
