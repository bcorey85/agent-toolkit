---
type: "Change"
change_type: "changed"
title: "The close tests only what a fix batch changed before the final proof, and never narrows a review for cost"
description: "After a fix batch /close-branch runs that batch's named tests beside the fresh reviewers; the targeted check, base runs and browser suites wait for the one final proof."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T09:05:00-06:00"}
seq: 5
origin: "session"
kind: "structured"
components: ["skill/close-branch"]
evidence: ["one paid close test"]
watches: []
queue: "6"
---

## Change

- After a fix batch: the tests of that batch by name, at the same time as the fresh reviewers. No targeted check, base run or browser suite before the final proof, apart from the browser test of a page a fix changed.
- A failure that looks older than the branch is saved by name and proven in the final step, never assumed.
- Cost and time never narrow the whole-branch read that wide fixes need.

## Evidence

One paid close of a real branch stopped at 49 minutes with no final proof. It ran near-whole apps after the fixes, the same failing tests on a base copy, browser tests twice, and a check of every test on the branch that never finished. It also skipped the whole-branch read to save money.

## Result

Not measured yet.
