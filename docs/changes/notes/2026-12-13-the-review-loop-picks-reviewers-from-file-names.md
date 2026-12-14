---
type: "Change"
change_type: "changed"
title: "The review loop picks reviewers from file names and counts and the code-reviewer reads its own churn"
description: "The review loop chooses reviewers and lenses from diff stat counts and file names only, never reads the diff body itself, hands the churn lookup to the code-reviewer, and leaves the weekly toolkit brief to the skill that started it."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-13T19:55:43-06:00"}
seq: 14
origin: "bench"
kind: "procedure-rule"
components: ["agent/review-loop", "skill/review"]
evidence: ["bench", "procedure run"]
watches: []
asked: "2026-12-13: user ruled a hotfix to cut review-loop main-session cost (label relabel loop, Opus setup reads, standalone /review in the fork) before the next work release."
proof: ["2026-12-13: read review-loop.md Step 1 to Step 3 at the branch head: no step reads the diff body or runs the churn log or toolkit_brief in the loop session; /review step 1 runs toolkit_brief once before the fork.", "2026-12-13: nativerev smoke, 5 defect trees at c71edcb7 plus 4 re-smoke cells at 290bf86d (cells in ~/dev/evals/nativerev-603smoke/cells): 0 relabel SendMessages, 0 --help calls, and every reviewer report passed check-labels on the first call; main-session cost per run 0.61-0.72 down to 0.16-0.19 plus 0.23-0.28 for the code-fork."]
queue: "603"
---

## Change

`claude/.claude/skills/_shared/review-loop.md` Step 1 drops the `toolkit_brief.py` call and says to choose reviewers and lenses from the `--stat`/`--numstat` counts and file names only, never reading the diff body or a changed file to make that choice (later steps still read code to check criteria and rule asks). Step 3 tells the code-reviewer to run the 30-day churn log itself in place of the loop pasting `Churn:` lines. `claude/.claude/skills/review/SKILL.md` runs `toolkit_brief.py` in the main session, its audience, before the fork.

## Evidence

Bench: in 50 of 50 runs the main session read the source diff itself although every reviewer reads it again, and ran toolkit_brief and the churn log; that text then re-read on every later turn as context grew from about 20K to 64K.

## Result

Procedure run only; the five-tree smoke on the queue item measures the main-session cost.

## Watch

-

## Back-out

Revert the Step 1 and Step 3 lines and the /review toolkit_brief line together.
