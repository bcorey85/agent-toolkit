---
type: "Change"
change_type: "changed"
title: "Share loop-end and telemetry writers between escape logging and review"
description: "Both escape commands use one operation. Pre-credit findings honor the review logger override without truncating errors."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-19T17:32:24-06:00"}
seq: 4
origin: "user"
kind: "fix"
components: ["skill/escape", "skill/review"]
evidence: ["log_escape.py and fix_loop_end.py escape before/after CLI and stream comparison", "LOG_REVIEW_FINDING_SCRIPT failure probe"]
watches: []
test: "tests/scripts/test_fix_loop_end.py::SeedAndEscapeTest.test_pr_triage_and_fix_share_one_pre_credit_finding"
asked: "2026-12-19: The user selected all three writer ownership findings and retained the separate retry and error policies."
queue: "817"
---

## Change

Read loop-end files through lib/loop_end.py. Pass the escape result directly to each command instead of capturing stdout. Share stream paths and appends through lib/telemetry_stream.py, leaving the stream list in append-jsonl-row. Use lib/review_row_logger.py for pre-credit findings.

## Evidence

The loop-end and escape commands imported each other. Branch recaps imported the escape command to append rows. A failing LOG_REVIEW_FINDING_SCRIPT override was ignored for pre-credit findings.

## Result

Both commands kept their telemetry-off responses. A retry repaired a missing pre-credit title without duplicating the finding, while a live escape suppressed another write. Relative stream paths kept their original bases. The override now reports exit 4 with the full multiline diagnostic. Skill logging stays best-effort with a ten-second timeout.

## Watch

-

## Back-out

Revert the writer and reader changes together.
