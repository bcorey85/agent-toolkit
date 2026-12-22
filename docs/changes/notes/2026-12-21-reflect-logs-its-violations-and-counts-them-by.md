---
type: "Change"
change_type: "added"
title: "Reflect logs its violations and counts them by category"
description: "/reflect logs a run row and one row per violation, and reflect_rows.py lists, closes and counts them by category."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-21T23:49:31-06:00"}
seq: 12
origin: "user"
kind: "user-rule"
components: ["skill/reflect", "script/reflect-rows"]
evidence: ["user rule"]
watches: []
test: "tests/scripts/test_reflect_rows.py::ReflectRowsTest.test_counts_totals_violations_over_the_counted_runs"
asked: "2026-12-21: asked by the user (log the engineering violations /reflect reports)"
unmeasured: "no work-log metric reads reflect rows, and no script test shows that a model follows the skill's logging steps"
queue: "936"
---

## Change

A new script, `telemetry/reflect_rows.py`, has the verbs `log`, `list`, `outcome` and `counts`. `/reflect` runs `list` before judging, `log` before reporting (or `log --stopped` when it stops early), and `outcome` when a violation is fixed or declined. `latest_findings` and `read_finding_texts` moved to `lib/review_findings_file.py`, and `parse_jsonl` is new in `lib/script_state_io.py`.

## Evidence

The user asked for counts of engineering violations by category, with the number of runs as the denominator.

## Result

One command prints violations per category and per run.

## Watch

-

## Back-out

Revert this change. Rows already written keep their own kinds, which review readers do not select.
