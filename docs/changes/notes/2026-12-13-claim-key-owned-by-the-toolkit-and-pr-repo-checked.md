---
type: "Change"
change_type: "fixed"
title: "Claim key owned by the toolkit and PR repo checked at open"
description: "lane_pr.py claims returns the lane's repo key and the open-PR path refuses a PR in another repo."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-13T23:07:57-06:00"}
seq: 22
origin: "session-report"
kind: "fix"
components: ["script/lane-pr"]
evidence: ["census"]
watches: []
test: "tests/scripts/test_land_lane_pr_and_suite.py::LandLanePrAndSuiteTest.test_opening_a_pr_refuses_an_existing_pull_request_in_another_repo"
---

## Change

`lane_pr.py claims --identity <identity>` adds the lane's repo key to its output. Opening a PR refuses a returned URL outside the lane's repo.

## Evidence

census

## Result

One owner for the repo key; callers stop rebuilding it.

## Watch

-

## Back-out

-
