---
type: "Change"
change_type: "changed"
title: "A vitest or jest failure that is already on the base no longer stops the close"
description: "The close run and the phase check follow a package script to vitest or jest and compare its failures test by test with the base."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-22T20:10:00-06:00"}
seq: 12
origin: "user"
kind: "fix"
components: ["skill/close-branch", "shared/review-loop"]
evidence: ["reproduction"]
watches: []
test: "tests/scripts/test_base_comparison.py::JsReportWholeCheckTest.test_the_same_vitest_failure_is_excused_and_named"
asked: "2026-12-22T19:09:34-06:00: the user said to work through every open non-bench queue item"
unmeasured: "How often a vitest or jest failure on the base stopped a close is not counted."
---

## Change

`lib/report_command.py` follows a package script, with its `pre` and `post` scripts, to the `vitest` or `jest` step it ends in, and adds that runner's report flags to the command. `lib/failure_report.py` reads vitest's junit report and jest's JSON report. A failed coverage threshold (checked on real jest 29 and 30 and vitest 5), a vitest bail, an unhandled error or async leak, a jest file that failed outside its tests, and a jest error with a `cause` are not compared. The report and base runs get each `node_modules` as a real folder of links, so a workspace package loads from that worktree. The close's rerun of failed unittest tests links each `node_modules` folder itself.

## Evidence

reproduction: a test run through `npm test` that failed the same way on the base stopped the close run.

## Result

Such a failure is excused and named. A command with a step after its tests, a workspace selector, a `make` target or a script that cannot be read stays red with the reason.

## Watch

A third-party package that imports a workspace package still loads the checkout's copy. yarn and bun were not measured: if they drop the added flags, the check stays red.

## Back-out

-
