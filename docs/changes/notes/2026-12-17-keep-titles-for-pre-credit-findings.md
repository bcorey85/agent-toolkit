---
type: "Change"
change_type: "fixed"
title: "Keep titles for pre-credit findings"
description: "The escape writer records a pre-credit finding first and explains why. It then tries to save the linked title; if that fails, it keeps the finding and reports the error."
generated: {"by": "claude-code/gpt-6.3-astra", "at": "2026-12-17T22:10:29-06:00"}
seq: 2
origin: "session-report"
kind: "fix"
components: ["script/log-escape"]
evidence: ["census"]
watches: []
test: "tests/scripts/test_log_escape.py::LogEscapeTest.test_pre_credit_title_links_to_the_finding"
queue: "444"
---

## Change

The escape writer records the pre-credit finding first, then tries to append an escape_text row linked by finding_id. The text row carries the title in desc and the boolean pre_credit: true. If the text append fails, the writer keeps the finding and reports the error with exit 4. Escape withdrawals ignore these titles. A successful finding append adds pre_credit_reason to the summary.

## Evidence

The new command regression found zero title rows on the original writer. The finding logger drops desc from the primary row.

## Result

All 60 focused tests passed. In a temporary repo a blocked text append kept the finding and returned exit 4. Retrying the same seed restored only the missing title, even after a later escape at that location.

## Watch

Readers counting escape text must exclude rows marked pre_credit: true.

## Back-out

Revert the writer and its regression together. Existing marked rows remain in the local text stream.
