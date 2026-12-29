---
type: "Change"
change_type: "changed"
title: "The close removes copies and second names until none is left"
description: "The close of a branch sends reviewers that look only for copies and second names, checks what each repair broke, looks again up to three times, and never says ready while one is left."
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

- `skills/close-branch/SKILL.md`, Step 2: in the app code two looks by `name-reviewer`, by a `copy-reviewer` for the server code and by one for the screens and docs; two `copy-reviewer`s for the tests. Only the second names look gets the ticket, and only a name that a criterion asks for is settled by it. `smell-reviewer` keeps the structure rules, leaves copies and names to them and files no nits. `docs-reviewer` goes out whenever app code changes.
- Step 3: a copy, second name or other upkeep fault is fixed whatever its size. It stays only by a ruling of the user that names it, or when a fresh `copy-reviewer` as judge agrees that a change to one must not reach the other. App code is fixed before tests.
- Step 4: after every batch of fixes a new `repair-reviewer` compares the tree before with the tree after and asks only what the repair broke. Fresh reviewers look again, at the repair's lines too, three looks at most. The looks end when each part is read whole and every line has its end, not when a look names nothing.
- Step 5: a fresh `plan-verifier` judges only the criteria that a fix touched and drives the plan's manual items, with at most a minute's wait each. A longer one goes to the person, with how to check it.
- Step 6: with one left, the close says "not finished" and shows both places. It never calls a branch clean, and names how many looks the list rests on.
- `refactor_flow.py branch-prep` runs jscpd from npm's cache when it can and gives up after 3 seconds with no network, not 70.
- `agents/copy-reviewer.md`, `agents/name-reviewer.md` and `agents/repair-reviewer.md` are new.

## Evidence

- Finished builds of four tickets still held 22 to 36 copies, second names and other upkeep faults each after the old close.
- Three looks by one general reviewer named 96 to 97% of the known rows in tests but 51 and 77% in app code, and passed over the same rows each time. One look by three app reviewers, split into names, server and screen, named 89 and 80%, two looks 95 and 90%.
- With the ticket the wrong finds of the names look fell from 18 to 12, but it let five counted names pass because the ticket's prose used the word. So the prose settles nothing now. That narrower paragraph has not been measured.
- A repair broke something that a person uses in 4 of 8 repaired builds, with every test green each time.

## Result

A first whole close, with an earlier text, took 66 minutes and 35 dollars on a practice build and ended "not finished": its third look still named copies. The check after each repair found two breaks that no test saw. The full recheck of the criteria, a second judge, test runs by the repair reviewer and waits for npm took about 27 of the minutes and found nothing, so they are cut or shortened. What is left in that build is not counted yet.

## Watch

-

## Back-out

Revert the commit. Nothing else reads the three new agents.
