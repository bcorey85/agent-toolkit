---
type: "Change"
change_type: "fixed"
title: "Landing check refuses cleanly on an unreadable claim; lane_pr claims mode"
description: "lane_pr.py claims prints an issue's per-repo claim records, and an unreadable claim that is the newest for its repo stops landing with a clear error."
generated: {"by": "claude-code/claude-sonnet-5-5", "at": "2026-12-13T22:52:14-06:00"}
seq: 21
origin: "session-report"
kind: "fix"
components: ["script/lane-pr", "script/issue-claims"]
evidence: ["focused tests"]
watches: []
test: "tests/scripts/test_land_lane_pr_and_suite.py::LandLanePrAndSuiteTest.test_refuses_cleanly_when_the_newest_claim_has_an_unreadable_pull_request_link"
queue: "627"
---

## Change

`lane_pr.py claims` reads one issue JSON on stdin and prints the reservations and per-repo claims. A claim comment with an unreadable pull request link that is the newest claim for its repo now makes the landing check refuse, with an error naming the issue, and no traceback.

## Evidence

Tests land a PR whose issue holds a newer claim for another repo, refuse a malformed newest claim, and list a reserved repo with no claim.

## Result

A second repo's newer claim no longer stops the first repo's landing.

## Watch

None.

## Back-out

Revert the change; the landing check counts claims from any repo again.
