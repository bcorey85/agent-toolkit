---
type: "Change"
change_type: "fixed"
title: "Landing check refuses cleanly on an unreadable claim; lane_pr claims mode"
description: "lane_pr.py claims prints an issue's per-repo claim records, and an unreadable claim stops landing with a clear error."
generated: {"by": "claude-code/claude-sonnet-5-5", "at": "2026-12-13T22:52:14-06:00"}
seq: 21
origin: "session-report"
kind: "fix"
components: ["script/lane-pr", "script/issue-claims"]
evidence: ["focused tests"]
watches: []
test: "tests/scripts/test_land_lane_pr_and_suite.py::LanePrAndSuiteTest.test_lands_when_another_repo_holds_a_newer_claim"
queue: "627"
---

## Change

`lane_pr.py claims` reads one issue JSON on stdin and prints the reservations and per-repo claims. A claim comment with an unreadable pull request link now makes the landing check refuse with an error naming the issue, with no traceback.

## Evidence

Tests land a PR whose issue holds a newer claim for another repo, refuse a malformed newest claim, and list a reserved repo with no claim.

## Result

A second repo's newer claim no longer stops the first repo's landing.

## Watch

None.

## Back-out

Revert the change; the landing check counts claims from any repo again.
