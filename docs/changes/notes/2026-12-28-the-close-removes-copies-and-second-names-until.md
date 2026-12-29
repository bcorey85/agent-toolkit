---
type: "Change"
change_type: "changed"
title: "The close removes copies and second names until none is left"
description: "The close of a branch sends reviewers that look only for copies and second names, keeps its own repair small, looks at that repair once more, and never says ready while a fault is open."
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

- `skills/close-branch/SKILL.md`, Step 2: one look at the whole branch. In the app code a `name-reviewer` with the ticket, a `copy-reviewer` for the server code and one for the screens and docs. In the tests `test-reviewer` names what to delete, then the copies in what stays. `smell-reviewer` keeps the structure rules and files no nits. `docs-reviewer` goes out whenever app code changes. Each reviewer writes its report to a file and answers in one line a find.
- Step 3: a copy, second name or other upkeep fault is fixed whatever its size. It stays only by a ruling of the user that names it, or when a fresh reviewer agrees that a change to one must not reach the other. A repair adds at most three files to the branch. A new shared helper is made only when every old place moves to it within that limit; else the branch does it as the older code does, and the last message names it as worth its own ticket.
- Step 4: the session reads its own repair against the list that the next reviewer gets. It repairs by four lines on callers, joins, names and wrappers. Then a fresh `repair-reviewer` asks what the repair broke, and a fresh `copy-reviewer` what it left for the next reader. Every later repair gets a `repair-reviewer`.
- Step 5: a fresh `plan-verifier` judges only the criteria that a fix touched and drives the plan's manual items, with at most a minute's wait each. A longer one goes to the person, with how to check it.
- Step 6: with a fault open, the close says "not finished" and shows both places. It never calls a branch clean, and says that a look passes over at least one such fault in six.
- `/code`, at the end of a phase, also looks up each new word: one thing has one word in code, tests, messages and docs.
- `refactor_flow.py branch-prep` runs jscpd from npm's cache when it can and gives up after 3 seconds with no network, not 70.
- `agents/copy-reviewer.md`, `agents/name-reviewer.md` and `agents/repair-reviewer.md` are new.

## Evidence

- Finished builds of four tickets still held 22 to 36 copies, second names and other upkeep faults each after the old close.
- Three looks by one general reviewer named 96 to 97% of the known rows in tests but 51 and 77% in app code, and passed over the same rows each time. One look by three app reviewers, split into names, server and screen, named 89 and 80%. Two looks with the texts that ship named 82 and 87% of a longer list.
- With the ticket the wrong finds of the names look fell from 18 to 12, but it let five counted names pass because the ticket's prose used the word. So the prose settles nothing now. That narrower paragraph named as much, with 7 fewer wrong finds than no ticket.
- In a whole close on a second build, 34 of the 35 app finds that were new in the later looks touched a line of an earlier repair. By a second reader's count half of them were faults that the branch had brought and half were made by the repair, and 10 repairs were taken back whole. So the later look starts at the repair and follows it to the callers and the older places, and the repair stays small.
- A repair broke something that a person uses in 4 of 8 repaired builds, with every test green each time.

## Result

A first whole close, with an earlier text, took 66 minutes and 35 dollars on a practice build and ended "not finished": its third look still named copies. The check after each repair found two breaks that no test saw. The full recheck of the criteria, a second judge, test runs by the repair reviewer and waits for npm took about 27 of the minutes and found nothing, so they are cut or shortened. Two more, with a later text, cost 41 and 45 dollars before their last checks. The text above is the cheaper form; its first whole run comes next.

## Watch

-

## Back-out

Revert the commit. Nothing else reads the three new agents.
