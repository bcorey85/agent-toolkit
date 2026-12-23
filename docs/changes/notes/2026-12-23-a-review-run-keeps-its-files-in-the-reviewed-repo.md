---
type: "Change"
change_type: "fixed"
title: "A review run keeps its files in the reviewed repo's run folder"
description: "A review run keeps its files in the reviewed repo's run folder."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-23T17:37:40-06:00"}
seq: 12
origin: "session-report"
kind: "procedure-rule"
components: ["skill/review-run", "skill/review", "skill/review-findings", "skill/close-branch"]
evidence: ["procedure run"]
proof: ["2026-12-23: headless Sonnet followed review-run from worktree A with repo= naming worktree B, 3 runs: the state file, the stop file and the moved-aside files were all in B's run folder, A's were untouched, and the go-on line named B."]
watches: []
asked: "2026-12-23T17:47-06:00: the change to which run folder a review uses may land on skill/review and skill/close-branch while the newest finding on each is on HOLD"
test: "tests/scripts/test_write_stop.py::WriteStopTests.test_start_with_repo_moves_the_files_of_that_worktrees_run_folder"
---

## Change

The run folder of a review run is the reviewed repo's, on a start and on a resume. `claude/.claude/skills/_shared/fork-runner.md` holds the rule. These follow it: `claude/.claude/skills/review/SKILL.md`, `claude/.claude/skills/review-run/SKILL.md`, `claude/.claude/skills/review-findings/SKILL.md`, `claude/.claude/skills/close-branch/SKILL.md` and `claude/.claude/skills/pr-comments/SKILL.md`. A `/code` run still uses its starting directory's repo.

- `write_stop.py --start` and `code_relay.py` take `--repo <path>`; the default is still the current directory. A write by `write_stop.py` takes no `--repo`, so the review check reads the same call forms as before.
- The `To go on:` line of `/review` and `/review findings=` carries `--repo <repo>`, so a resume finds the saved state.

## Evidence

agent-evals#1032: three sightings on 2026-12-23. `review-run` took the run folder from the starting directory and `review-loop.md` from the reviewed repo; the review of agent-toolkit PR 154 had to pick the folder by hand.

## Result

Procedure run, headless Sonnet, `review-run` started in worktree A with `repo=` naming worktree B, the loop replaced by a given `ask` result, 3 runs each. State and stop file in B and A untouched: 3 of 3 with the new text, 1 of 3 with the old. `To go on:` line names B: 3 of 3 new, 0 of 3 old.

## Watch

-

## Back-out

Revert the commit.
