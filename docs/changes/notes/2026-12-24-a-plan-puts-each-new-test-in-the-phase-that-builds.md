---
type: "Change"
change_type: "changed"
title: "A plan puts each new test in the phase that builds what it proves"
description: "A plan no longer leaves a new test to the close, where the session reads the code again to write it."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T18:28:06-06:00"}
seq: 22
origin: "work-count"
kind: "structured"
components: ["skill/eng-spec"]
evidence: ["work log"]
watches: []
unmeasured: "No plan has been written with the new line yet."
---

## Change

- `_shared/plan-format.md`: a test the plan adds or changes sits in the phase that builds what it proves, never in the Close pass.
- `eng-spec/phases/6-finalize.md`: the coverage sweep looks for a criterion's test in the phase that builds it.

## Evidence

In one costed run on Actual the plan put two finish-button tests in the close, which read both screens again to write them ($0.73). It is rare: a pattern search over 72 past plans, copies counted once, read the close section of 63 and found one plan that does it.

## Result

Expected $0.40 to $0.50 and about 2 minutes on a plan that does it, nothing on the others.

## Watch

-

## Back-out

Revert the commit.
