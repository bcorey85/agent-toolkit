---
type: "Change"
change_type: "added"
title: "A violation the user caught is logged apart from the reflect rate"
description: "reflect_rows.py catch logs a violation the user caught, with source=user and no run row, and counts shows those apart."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T08:19:54-06:00"}
seq: 1
origin: "session-report"
kind: "fix"
components: ["script/reflect-rows"]
evidence: ["user report"]
watches: []
test: "tests/scripts/test_reflect_rows.py::ReflectRowsTest.test_a_user_catch_is_counted_apart_from_the_runs_and_the_rate"
queue: "952"
---

## Change

`reflect_rows.py catch` reads the same findings JSON as `log` and writes one violation row each with `source=user`, and no run row. `log` writes `source=reflect`, a stored row with no source reads as reflect, and a violation reported again or given an outcome keeps its source. `counts` puts user catches in a second table with no per-run column, and `list` marks them. `counts` no longer takes `--repo`, which it ignored.

## Evidence

user report

## Result

A violation the user catches is recorded, and the counted runs and the per-run rate of `/reflect` do not move.

## Watch

-

## Back-out

Revert this change. Rows already written with `source=user` then count with the reflect rows.
