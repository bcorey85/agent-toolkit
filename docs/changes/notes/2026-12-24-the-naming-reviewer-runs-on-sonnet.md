---
type: "Change"
change_type: "changed"
title: "The naming reviewer runs on Sonnet in place of Opus"
description: "With the same text, Sonnet finds 92% of the naming clashes that Opus finds, for half the money and with no false find."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T21:53:49-06:00"}
seq: 37
origin: "bench"
kind: "fix"
components: ["agent/domain-language-reviewer"]
evidence: ["bench"]
watches: []
unmeasured: "Three finished branches, two runs each. Not yet in a real close."
---

## Change

- `_shared/reviewer/packs/domain-language.md`: model `sonnet`.

## Evidence

Three finished branches, 34 clashes, two runs each per model: Opus finds 18.0 a run, Sonnet 16.5. Worth a change: 95% against 82%. No false find in either. 0.99 against 0.49 dollars a branch.
Set before the runs: at least 80% of what Opus finds, at most one false find a branch, at least 70% worth a change.

## Result

Expected: nearly the same clashes found per close for half the money, and about one find more a branch that changes nothing.
