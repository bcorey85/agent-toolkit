---
type: "Change"
change_type: "fixed"
title: "Landing check reads claims per repo (lib/issue_claims.py)"
description: "The landing check counts only claims made in the PR's own repo."
generated: {"by": "claude-code/claude-sonnet-5-5", "at": "2026-12-13T22:48:58-06:00"}
seq: 20
origin: "session-report"
kind: "fix"
components: ["script/lane-pr", "script/issue-claims"]
evidence: ["focused tests"]
watches: []
test: ""
queue: "627"
---

## Change

Add `lib/issue_claims.py`, the one claim-comment parser. `lane_pr.active_pr_claim` now counts only claims in the PR's own repo.

## Evidence

Focused tests for the parser and the landing check.

## Result

No landing check is loosened.

## Watch

None.

## Back-out

Revert the change; the landing check goes back to counting claims from any repo.
