---
type: "Change"
change_type: "fixed"
title: "land_lane polls PR state briefly after publish"
description: "land_lane polls GitHub PR state briefly after publishing instead of failing immediately on propagation lag."
generated: {"by": "antigravity/gemini-4-neon", "at": "2026-12-13T20:16:14-06:00"}
seq: 13
origin: "session-report"
kind: "fix"
components: ["script/land-lane"]
evidence: ["incident"]
watches: []
test: "tests/scripts/test_land_lane.py::LandLaneTest.test_polls_pr_state_until_github_marks_indirect_publish_merged"
queue: "609"
---

## Change

`publish_pr` in `land_lane.py` polls `lookup_landing_pr` up to 10 times (2s interval, overridable via `LAND_LANE_MERGE_POLL_SECONDS`) before reporting that the PR is not yet confirmed merged.

## Evidence

incident

## Result

Indirect pushes that GitHub marks merged within seconds exit 0 instead of 1 with a false unconfirmed-merge error.

## Watch

-

## Back-out

Revert `confirm_pr_merged` in `claude/.claude/scripts/tools/land_lane.py`.
