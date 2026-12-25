---
type: "Change"
change_type: "changed"
title: "The fixes' own tests run before the second review"
description: "The close runs the tests the fixes added or changed, once, before the second review reads them."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T01:35:13-06:00"}
seq: 1
origin: "bench"
kind: "procedure-rule"
components: ["skill/close-branch"]
evidence: ["real run"]
watches: []
proof: ["2026-12-24: two of four full closes on copied repos ran the changed tests before the second review; no broken test reached the reviewer."]
unmeasured: "No close has run with the new text."
---

## Change

`skills/close-branch/SKILL.md`, Step 3: when a second review follows, the tests the fixes added or changed run once first, and what is red is fixed. No other test, lint or type check runs there, and Step 5 does not repeat them when nothing changed since. Before, the text forbade every test before Step 5.

## Evidence

real run: four closes, a pattern and not a proof. Two ran the changed tests before the second review against the text, and no broken test reached the reviewer. Two did not run them all, and in both the paid reviewer found a new test that failed on every run; in one it was the only finding. It spent at most 0.25 of 1.20 USD and 0.37 of 1.62 USD on that, about a minute each.

## Result

Not run.

## Watch

In coming closes, count the changed tests that are red when the second review starts.

## Back-out

Revert the commit.
