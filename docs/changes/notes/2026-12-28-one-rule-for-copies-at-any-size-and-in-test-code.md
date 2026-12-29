---
type: "Change"
change_type: "changed"
title: "One rule for copies, at any size and in test code too"
description: "A copy counts at any size and in test code, for the builder, the structure reviewer, the copy reviewer and /refactor. Two pieces stay apart only when a change to one must not reach the other."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-28T20:30:28-06:00"}
seq: 33
origin: "user"
kind: "user-rule"
components: ["agent/coder", "agent/smell-reviewer", "skill/refactor"]
evidence: ["user rule", "controlled replay"]
watches: []
asked: "2026-12-28: the user wants one rule, one place and one name in the code they maintain, and small repeats and test setup count"
unmeasured: "Its effect on the builder and on /refactor alone is not measured."
queue: "1102"
---

## Change

- `skills/_shared/rules/copies.md`: the floor of 8 lines is gone, test code counts as a site, and the only reason to leave two apart is a change to one that must not reach the other, named. The rule fills `agents/coder.md`, the structure reviewer and `agents/copy-reviewer.md`.
- The structure reviewer's line against small abstractions and its separate line for test code are gone: the one rule covers both.
- `skills/refactor/scripts/refactor_flow.py`: the prompts for candidate pairs point to the same rule.

## Evidence

Shown a near copy side by side, the reviewer named 38 of 39 with a plain rule that a second version is a defect, and 3 of 39 without it. The old text told it to pass over blocks under 8 lines and small repeats.

## Result

Not run on a real branch yet.

## Watch

-

## Back-out

Revert the commit.
