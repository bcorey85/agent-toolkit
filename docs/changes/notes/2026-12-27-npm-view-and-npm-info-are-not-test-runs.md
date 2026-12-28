---
type: "Change"
change_type: "fixed"
title: "npm view and npm info are not test runs"
description: "A package lookup that names a test runner, such as npm view vitest, was refused as a test run. Lookups now pass; test runs are judged as before."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-27T19:20:00-06:00"}
seq: 6
origin: "session-report"
kind: "fix"
components: ["script/memory-cap-scope"]
evidence: ["reproduction", "command run"]
watches: []
---

## Change

`npm view` and `npm info` count as lookups, whatever package they name. A test run in the same command is still judged on its own.

## Evidence

`npm view vitest version` was denied as a test run while a plan's packages were being looked up.

## Result

50 replayed hook calls, before and after: 14 lookups pass unchanged, five mixed commands keep the memory cap on their test, 31 verdicts are the same. A test run beside a lookup in one command is still capped or denied.

The user approved this change to a hook on 2026-12-27.

## Watch

Nothing.

## Back-out

Remove the two lines from `runs_tests_in`.
