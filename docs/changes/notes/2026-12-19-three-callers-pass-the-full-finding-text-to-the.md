---
type: "Change"
change_type: "fixed"
title: "Three callers pass the full finding text to the logger"
description: "The review driver, the plan-verifier and log_escape pass a finding's full text to the logger."
generated: {"by": "claude-code/claude-sonnet-5-5", "at": "2026-12-19T23:54:14-06:00"}
seq: 10
origin: "user"
kind: "fix"
components: ["script/review-rows", "script/verifier-rows-store", "script/log-escape"]
evidence: ["tests/scripts/test_log_escape.py"]
watches: []
test: "tests/scripts/test_log_escape.py::LogEscapeTest.test_pre_credit_title_links_to_the_finding"
---

## Change

The review driver, the plan-verifier and log_escape's pre-credit write add a desc word, the title, a blank line and the body, to the first row of each finding. The plan-verifier used to cut the title to 200 characters on one line. Later rows of a finding (settlement, ask, ruling) pass no text.

## Evidence

The log_escape test reads the finding_text row of a pre-credit write: its finding_id is the finding row's and its text starts with the title.

## Result

Every first finding row from these three callers has its full text in finding-text.jsonl.

## Watch

-

## Back-out

Remove the desc word from the three callers. Rows already written stay in the local file.
