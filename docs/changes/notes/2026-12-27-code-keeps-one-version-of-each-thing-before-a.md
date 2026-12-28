---
type: "Change"
change_type: "changed"
title: "Code keeps one version of each thing before a phase stops"
description: "/code ends each phase by opening every pair the helper search lists and keeping one version, or naming the rule that keeps two; the search now covers test helpers and prints one line for each pair."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-27T19:48:55-06:00"}
seq: 7
origin: "user"
kind: "user-rule"
components: ["skill/code", "skill/coder-core", "script/refactor-flow"]
evidence: ["user ruling", "controlled replay"]
watches: []
asked: "2026-12-27: The user asked that code built through /code stop leaving second versions of things that already exist."
---

## Change

- `/code` § Build the phase gets one step: a second version is a defect; keep one, or name the rule that must be able to change for one and not the other. The stop names each pair left as two.
- `refactor_flow.py helpers` compares test helpers with test files, adds jscpd's repeated blocks, matches same names, and prints one line for each pair, strongest first, with no shape strings.
- `coder-core` drops the `HELPER TRIAL` request after that search.

## Evidence

Old against new toolkit on the finished diffs of four public changes, Opus, medium effort, two runs a side on three and one on the fourth. Cases, copies and bar were written down before the first run.

## Result

Known copies gone: old 3 of 14, new 9 of 14 (5 more half gone). Test helpers: old 1 of 10, new 5 of 10. Pairs that must stay apart: old merged one once; new merged none, but removed one unrequested pair of limits in both runs and asked about it. Type checks and tests: no new failure. Extra change lines: old 4,169, new 5,776. Cost: old 2.43 USD a run, new 2.65. Fourteen runs cannot separate the parts of this change.

## Watch

Stops that list many pairs left as two, merges that change behavior, and phase ends that run out of budget.

## Back-out

Revert the commit.
