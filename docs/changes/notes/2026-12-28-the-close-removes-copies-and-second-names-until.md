---
type: "Change"
change_type: "changed"
title: "The close removes copies and second names until none is left"
description: "The close of a branch sends readers that look only for copies and second names, checks what each repair broke, looks again up to three times, and never says ready while one is left."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-28T20:30:26-06:00"}
seq: 32
origin: "user"
kind: "user-rule"
components: ["skill/close-branch", "agent/copy-reviewer", "agent/name-reviewer", "agent/repair-reviewer", "agent/smell-reviewer"]
evidence: ["user rule", "controlled replay"]
watches: []
asked: "2026-12-28: the user wants no copy, second name or other upkeep fault left in a closed branch, and does not accept a target above zero"
unmeasured: "The whole close has not been counted yet. A blind count on two finished builds that this text was not tuned on follows."
queue: "1102"
---

## Change

- `skills/close-branch/SKILL.md`, Step 2: `name-reviewer` reads the app code for names, one `copy-reviewer` each reads the server and the screen code for copies, and two read the tests. `smell-reviewer` keeps the structure rules, leaves copies and names to them and files no nits. `docs-reviewer` goes out whenever app code changes.
- Step 3: a copy, second name or other upkeep fault is fixed whatever its size. It stays only by a ruling of the user that names it, or when a fresh `copy-reviewer` as judge agrees that a change to one must not reach the other. App code is fixed before tests.
- Step 4: after every batch of fixes a new `repair-reviewer` compares the tree before with the tree after and asks only what the repair broke. Fresh readers look again, at the repair's lines too, three looks at most. The looks end when each part is read whole and every line has its end, not when a look names nothing.
- Step 6: with one left, the close says "not finished" and shows both places.
- `agents/copy-reviewer.md`, `agents/name-reviewer.md` and `agents/repair-reviewer.md` are new.

## Evidence

- Finished builds of four tickets still held 22 to 36 copies, second names and other upkeep faults each after the old close.
- Three looks by one general reader named 96 to 97% of the known rows in tests but 51 and 77% in app code, and passed over the same rows each time. One look by three app readers, split into names, server and screen, named 89 and 80%.
- 11 of the 18 wrong finds of the names reader were words that the ticket itself used, so it gets the ticket.
- A repair broke something that a person uses in 4 of 8 repaired builds, with every test green each time.

## Result

A first whole close, with an earlier text, runs on a practice build. What is left is not counted yet.

## Watch

-

## Back-out

Revert the commit. Nothing else reads the three new agents.
