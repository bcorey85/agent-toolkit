---
type: "Change"
change_type: "fixed"
title: "Plan-verifier gets the close-check log path only when the log exists"
description: "The review loop's Step 8 prompt names close-check.log only when that file exists."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T11:27:44-06:00"}
seq: 5
origin: "session-report"
kind: "fix"
components: ["skill/code"]
evidence: ["issue #951"]
watches: []
test: ""
queue: "951"
---

## Change

Step 8 of `claude/.claude/skills/_shared/review-loop.md` gives plan-verifier the close check's result and command, and adds the path to `close-check.log` only when that file exists.

## Evidence

Issue #951: when the suites-on-GitHub setting skipped the full check, the verifier was given the path of a log that was never written, spent a step finding that out and reported it.

## Result

The prompt no longer names a missing file. No run has used the new wording yet.

## Watch

-

## Back-out

-
