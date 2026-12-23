---
type: "Change"
change_type: "changed"
title: "The close checks criteria before the full tests"
description: "The close checks the ticket's criteria before the full tests, and a fix agent no longer runs the close's own tests."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T21:25:19-06:00"}
seq: 8
origin: "user"
kind: "procedure-rule"
components: ["skill/code", "skill/close-branch", "agent/plan-verifier", "skill/coder-core", "script/criteria-dry-run"]
evidence: ["procedure run", "census"]
watches: []
asked: "2026-12-22T17:07:00-06:00: the user ordered the slow close treated as a hotfix and fixed at once by the main session"
proof: ["The close replay of 2026-12-22 (planbench-django runs19/close967/replay) ran plan-verifier to a clean result at 20:43 with no full suite or close run before it."]
unmeasured: "The full close time and the effect of the coder rule: the replay was stopped before its full suite, and the coder rule came after it began"
queue: "967"
---

## Change

The close of a run now checks the ticket's criteria before it runs the full tests. A criteria gap that needs no ruling
gets one fix pass and a second check first, so its fix no longer sends the finished tests round again.

- `claude/.claude/skills/_shared/review-loop.md`: plan-verifier is Step 7, the full suite and the close run are Step 8.
- `claude/.claude/skills/_shared/closing-phases.md`, `claude/.claude/skills/close-branch/SKILL.md` and
  `claude/.claude/agents/plan-verifier.md`: the same order.
- `claude/.claude/scripts/tools/criteria_dry_run.py`: a plan command with no close result yet is reported as not run,
  not as a failed check. The credit step still refuses a tree without the close run.
- `claude/.claude/skills/coder-core/SKILL.md`: a coder leaves the full suites, whole browser specs, the plan's criteria
  check and comparisons with the base branch to the run, even when the run notes ask for them.

## Evidence

The WH-200 bench run of 2026-12-22 on v1.14.0 spent 5 h 5 min in its close. It ran the final tests, found a bug in the
criteria check that followed, fixed it and ran most of the tests again.

The close was replayed from the same starting tree (runs19/close967/replay, 17:12 to 21:25, stopped by hand). The first
criteria check with no gap ended at 20:43, before any full suite or close run. One fix agent got the run notes and spent
66 of its 75 minutes on wide tests, browser tests, the criteria check and base comparisons.

## Result

The order held in the replay. The replay did not reach the full suite or the close run: a lint failure in a stray file
of the bench's starting tree could not be cleared. The closing commands took 25 min 42 s in a separate run on that tree.
The coder rule was written after the replay began, and its effect is not measured.

## Watch

-

## Back-out

Revert the pull request.
