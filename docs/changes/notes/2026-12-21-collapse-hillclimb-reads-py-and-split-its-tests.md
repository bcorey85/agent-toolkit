---
type: "Change"
change_type: "changed"
title: "Collapse hillclimb_reads.py and split its tests"
description: "Collapse hillclimb_reads.py below 800 lines by unifying read-log lookup, run-item sync, and moment validation into their existing lib owners, and split test_hillclimb_reads.py by behavior."
generated: {"by": "antigravity/gemini-neon", "at": "2026-12-21T21:59:39-06:00"}
seq: 9
origin: "session-report"
kind: "fix"
components: ["skill/hillclimb"]
evidence: ["issue-895"]
watches: []
test: ""
queue: "895"
---

## Change

Consolidated four repeated read-log and compaction-verdict lookup sites into `reader_compaction.ReadLog` (replacing the standalone `counting_verdict` helper with `ReadLog.counting_verdict`), unified run-item discovery and lookup in `run_rendering`, and moved moment semantic validation and save-result formatting into `reader_moments`. Split `tests/scripts/test_hillclimb_reads.py` into shared `hillclimb_reads_test_support.py` plus three behavior test files, keeping all 91 tests and assertions intact.

## Evidence

Issue #895 (with merged #896): `hillclimb_reads.py` (939 lines) and `test_hillclimb_reads.py` (1521 lines) exceeded the 800-line limit.

## Result

`hillclimb_reads.py` is 743 lines and every split test file is under 660 lines; all 128 hillclimb tests and `tests/lint.sh` pass, and all 8 CLI invocations on real saved run `910d6d45a59e` produce byte-for-byte identical output and exit codes.

## Watch

-

## Back-out

Revert the commit on branch `collapse/895-hillclimb-reads`.
