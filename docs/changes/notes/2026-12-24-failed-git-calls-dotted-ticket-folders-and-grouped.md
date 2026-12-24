---
type: "Change"
change_type: "fixed"
title: "Failed git calls, dotted ticket folders and grouped criteria ids are read right"
description: "Failed git calls, dotted ticket folders and grouped criteria ids no longer read as nothing to report."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T08:03:20-06:00"}
seq: 2
origin: "user"
kind: "fix"
components: ["script/git-preflight", "script/plan-criteria", "script/goal-blind-research", "script/steering-files", "script/claude-doctor"]
evidence: ["reproduction"]
watches: []
test: "tests/scripts/test_goal_blind_research.py::TestGoalBlindResearch.test_a_source_ticket_in_a_dot_folder_is_excluded_from_research"
---

## Change

- `git_preflight.py` prints a FAIL line for a git call that fails. Before, a folder that is no repo printed `PREFLIGHT OK`.
- One reader parses `acceptance-criteria.md`, so a line that names AC1 and AC2 gives both ids to the drift check. A criteria line that is not in the `- **AC1** — text` form now fails `plan_check.py check`, with and without `--final`: a bold id with a colon always, and an id that is not bold when the spec cites it. Both passed before.
- Goal-blind research leaves out a ticket folder whose name starts with a dot.
- The steering-file map finds agent files through the folder `~/.claude` links to, so hillclimb lists them again.
- `claude-doctor.sh` runs shellcheck on the top-level scripts too.

## Evidence

A whole-repo `/reflect` audit.

## Result

Over 8379 real criteria files, no file the old reader read now raises. Of the 205 that differ, 33 were duplicate-id errors before and now read, and 32 give fewer ids because their lines are unbolded. shellcheck is not installed on this machine, so the wider doctor check was not run.

## Watch

-

## Back-out

Revert the commit.
