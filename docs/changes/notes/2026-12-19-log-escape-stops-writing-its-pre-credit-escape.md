---
type: "Change"
change_type: "removed"
title: "Log_escape stops writing its pre-credit escape_text title row"
description: "log_escape no longer writes its own pre-credit escape_text title row."
generated: {"by": "claude-code/claude-sonnet-5-5", "at": "2026-12-19T23:54:16-06:00"}
seq: 11
origin: "user"
kind: "fix"
components: ["script/log-escape"]
evidence: ["tests/scripts/test_log_escape.py"]
watches: []
test: "tests/scripts/test_log_escape.py::LogEscapeTest.test_pre_credit_title_links_to_the_finding"
---

## Change

A pre-credit finding no longer gets an escape_text row with pre_credit true. Its title now travels as the finding_text row the logger writes. Old pre-credit rows in a local escape-text.jsonl stay skipped by the live-row filter.

## Evidence

The log_escape test: a pre-credit write leaves no escape_text row and one finding_text row with the finding's id.

## Result

No reader used the pre-credit title row, so nothing loses data, and one write path carries finding text.

## Watch

-

## Back-out

Restore the pre-credit title append in log_escape. Rows already written stay in the local file.
