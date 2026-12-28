---
type: "Change"
change_type: "changed"
title: "A plan's size is added up from its files, and one overrun corrects the rest"
description: "A plan estimates feature lines file by file from the length of a like file. /code raises the estimates that are left when the phases so far ran over, and asks about the size once."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-27T20:50:00-06:00"}
seq: 10
origin: "user"
kind: "fix"
components: ["shared/plan-format", "skill/code", "skill/eng-spec"]
evidence: ["census", "controlled replay"]
watches: []
asked: "2026-12-27: the user reported a branch that went over its size estimate and said yes to finding the cause and fixing the estimates"
---

## Change

- `claude/.claude/skills/_shared/plan-format.md`: once the files are listed, the plan estimates each one from the real length of a like file, never backwards from a limit. The phase rows add them up.
- `claude/.claude/skills/code/SKILL.md`, **Size**: what is left is forecast as its estimates times built over planned so far, when that is above 1. The ask about size comes once. After the user goes on, it comes back only when the forecast grows by another fifth.
- To stay in the word budget, three phrases of `claude/.claude/skills/eng-spec/phases/6-finalize.md` are gone. No step changed.

## Evidence

census: one screen branch was planned at 630 feature lines for five phases and came to 1,039. In the four phases checked file by file, no built file was missing from the plan. The largest phase had 240 lines for 15 files, 16 a file; the real files had 30. After it, the size check still used the low estimates of the later phases.

## Result

Fresh sessions estimated the same finished plan before the build. Lines of the five phases, as committed 1,207; the error is added up over the phases.

| Estimate | Lines | Error |
| --- | --- | --- |
| The plan itself | 630 | 577 |
| Per phase, two runs | 1,150 and 1,345 | 321 and 294 |
| Per file, two runs | 1,216 and 1,407 | 129 and 224 |
| Per phase with the plan's own numbers in view, two runs | 980 and 980 | 227 and 227 |

One plan only: the other three were no blind test, because later snapshots held the built code. A planner that estimates while it writes the plan has not been tried.

The new forecast, replayed on that branch by hand, gives about 1,550 lines for all seven phases after the first one. The five built phases and the two that moved out, scaled the same way, come to about the same.

## Watch

The next plans: built lines over planned lines for each branch, and how often a stop asks about size.

## Back-out

Revert the commit.
