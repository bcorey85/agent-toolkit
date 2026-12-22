---
type: "Change"
change_type: "fixed"
title: "Deferred-to-CI phase refusals name commit, push, CI wait and tick"
description: "When targeted phase checks are deferred to CI, plan_edit.py tick and review_driver.py name commit, push, wait for green CI, and tick instead of suggesting a targeted rerun."
generated: {"by": "antigravity/gemini-neon", "at": "2026-12-21T21:58:12-06:00"}
seq: 10
origin: "session-report"
kind: "fix"
components: ["skill/code", "script/review-loop"]
evidence: ["issue #918"]
watches: []
test: "tests/scripts/test_plan_edit.py::PlanEditAndRelayCountsTests.test_tick_refuses_deferred_to_ci_phase_and_names_commit_push_ci_and_tick"
asked: "2026-12-21: User approved landing the deferred-to-CI refusal in review_driver despite the 2026-11-22 HOLD on the stale prose check, which this change does not touch."
queue: "918"
---

## Change

Added `plan_edit.deferred_phase_refusal` and called it from both `plan_edit.py tick` and `review_driver.require_phase_evidence` so a deferred-to-CI phase check refuses with the CI state and the next steps (commit the phase, push the branch, wait for the CI run on that commit to pass, then run `plan_edit.py tick`). When the CI run has completed without passing, the refusal says to read it, fix the cause, rerun the targeted check, commit, push and wait for the new run, or to rerun a cancelled or flaky run.

## Evidence

Issue #918: with suites-on-GitHub enabled, `plan_edit.py tick` told callers to rerun `full_check.py --targeted` and `review_driver.py` emitted a generic missing-evidence blocker, causing `/code` forks to stop for unnecessary rulings.

## Result

Deferred-to-CI phase checks still refuse until CI is green, and the refusal names the exact commit, push, CI wait, and tick steps.

## Watch

-

## Back-out

-
