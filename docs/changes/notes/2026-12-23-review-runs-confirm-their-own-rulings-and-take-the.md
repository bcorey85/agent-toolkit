---
type: "Change"
change_type: "fixed"
title: "Review runs confirm their own rulings and take the base from the reviewed repo"
description: "A /review or /close-branch run with no /code run confirms its own user rulings; a findings run takes its default base from the reviewed repo."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-23T22:38:12-06:00"}
seq: 17
origin: "session-report"
kind: "fix"
components: ["agent/review-loop"]
evidence: ["session-report"]
watches: []
test: "tests/scripts/test_phase_rulings.py::PhaseRulingsTests.test_review_run_without_code_run_confirms_only_its_own_rulings"
queue: "1049"
---

## Change

`phase_rulings.py` identifies a run with no `start.json` by `review-run.id`, which `write_stop.py --start` renews for a review run and `close_state.py preflight` renews for a close run. `skills/review-findings/SKILL.md` step 1 reads the default base with `git -C <repo>`. `lane_check.py` says it never runs the verify-branch check, in place of saying that no review credit exists yet.

## Evidence

session-report

## Result

A recorded user ruling is confirmed by `list` and `verify` in a review or close run, and a ruling from an earlier run is refused.

Limit: a `start.json` left by a finished /code run still names the run. There, review and close runs stamp and confirm that /code run's id, so a ruling from an earlier review in the same worktree is still confirmed, as before.

## Watch

-

## Back-out

Revert the commit.
