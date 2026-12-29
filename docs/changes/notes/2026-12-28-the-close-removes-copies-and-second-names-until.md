---
type: "Change"
change_type: "changed"
title: "The close removes copies and second names until none is left"
description: "The close of a branch sends reviewers that look only for copies and second names, moves the older places that do the same to one piece or asks once, looks once more after the repair, and never says ready while a fault is open."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-28T20:30:26-06:00"}
seq: 32
origin: "user"
kind: "user-rule"
components: ["skill/close-branch", "skill/code", "skill/coder-core", "agent/coder", "agent/copy-reviewer", "agent/name-reviewer", "agent/repair-reviewer", "agent/smell-reviewer"]
evidence: ["user rule", "controlled replay"]
watches: []
asked: "2026-12-28: the user wants no copy, second name or other upkeep fault left in a closed branch, and does not accept a target above zero"
unmeasured: "The whole close has not been counted yet. A blind count on two finished builds that this text was not tuned on follows."
queue: "1102"
---

## Change

- `skills/close-branch/SKILL.md`, Step 2: the first look at the whole branch. In the app code two `name-reviewer`s with the ticket, two `copy-reviewer`s for the server code and one for the screens and docs, and one `copy-reviewer` for the tests. The two of a pair start from opposite ends of the diff. A close with one of each named 139 copies and names in the app code, one with two of each and a third look 278, and 27 to 29 of what the first left had never been named (two counts; filed finds, not judged faults). `test-reviewer` names what to delete. A test it kept is not deleted on another reviewer's word, and `agents/plan-verifier.md` calls a test covered only by one with the same input shape: one trial close deleted a kept test whose named twin had another. `smell-reviewer` keeps the structure rules and files no nits. `docs-reviewer` goes out whenever app code changes. Each reviewer writes its report to a file and answers in one line a find.
- Step 3: a copy, second name or other upkeep fault is fixed whatever its size. It stays only by a ruling of the user that names it, or when a fresh reviewer agrees that a change to one must not reach the other. A repeat between the branch and older code is a fault too: the close first lists every place that does the same, by what it does, then moves each one to one piece when that takes 5 files or fewer that the branch has not changed, counted for each repeat alone (user, 2026-12-28). Above 5 it moves none and makes no new helper: it asks once, after its repairs, with the places, the files and its recommendation, here or in a cleanup branch. It is not ready before the answer and never asks it twice. A piece that older code already has is used without a count, opened up first when it is private to its file. A repeat counted at 4 files or more waits until the repair reviewer has counted it again: two careful readers gave 5 and 6 files for the same one, and the limit stands between them. It first rules whether a change to one place would have to reach the others: when it reaches none, the places only look alike, nobody is asked, and the last message names them with the reason. The question for the rest offers here or a cleanup branch, never to leave them: one close recommended "leave" for two of three. That older code does the same is no longer a reason to leave a fault in. The limit has one home, `skills/_shared/rules/repeat-reach.md`, filled into `agents/coder.md` and `agents/repair-reviewer.md`. Older code that repeats itself with no side from the branch is left alone. A wrapper round one call is no helper, however many places make that call. The close's list holds one line a find, never a group, and before the last checks each report is held against it and the code: one close wrote its fixes as groups and left 3 to 7 finds without a word.
- Step 4: the session repairs by five lines on callers, joins, names, wrappers and what is left over, and reads its own repair against them. Then a fresh `repair-reviewer` asks what the repair broke, and fresh reviewers for names, copies and structure read the branch's app code a second time. The tests get one look and one repair. There is no third look. Every later repair gets a `repair-reviewer`. Its report lists every new piece of the repair with the places that still do its job by hand, and every check that the repair took out with what writes the state it read: one trial close left a late helper half used and dropped a check that was needed, and no report named either. A place left by hand stays apart only with the change that must not cross, and the close lists it; the next trial close left three files whose report said that they give the same answer anyway, and never asked about a test helper with 33 older places. The files of a repeat are counted against the tree before the close: in one trial a repair had already changed two of seven files, so a repeat over the limit came in under it and nobody was asked. `skills/code/SKILL.md` points to the shared rule in place of its own wording of the limit.
- Step 5: a fresh `plan-verifier` judges only the criteria that a fix touched and drives the plan's manual items, with at most a minute's wait each. A longer one goes to the person, with how to check it.
- Step 6: with a fault open, the close says "not finished" and shows both places. It never calls a branch clean, and says that the app code had two looks and the tests one, and that these miss about one such fault in six.
- `skills/coder-core/SKILL.md` opens with the purpose, what the ticket asks in code that the next developer can read and change safely, and says that code with one rule in two places or two names for one thing is not done. Not measured. The words it cost came out of repeats in the same file.
- `/code` follows the same limit of 5 files at the end of a phase: above it, the stop names the repeat under "Left as two" and does not ask. It also looks up each new word: one thing has one word in code, tests, messages and docs.
- `refactor_flow.py branch-prep` runs jscpd from npm's cache when it can and gives up after 3 seconds with no network, not 70.
- `agents/copy-reviewer.md`, `agents/name-reviewer.md` and `agents/repair-reviewer.md` are new.

## Evidence

- Finished builds of four tickets still held 22 to 36 copies, second names and other upkeep faults each after the old close.
- Three looks by one general reviewer named 96 to 97% of the known rows in tests but 51 and 77% in app code, and passed over the same rows each time. One look by three app reviewers, split into names, server and screen, named 89 and 80%. Two looks with the texts that ship named 82 and 87% of a longer list.
- With the ticket the wrong finds of the names look fell from 18 to 12, but it let five counted names pass because the ticket's prose used the word. So the prose settles nothing now. That narrower paragraph named as much, with 7 fewer wrong finds than no ticket.
- In a whole close on a second build, 34 of the 35 app finds that were new in the later looks touched a line of an earlier repair. By a second reader's count half of them were faults that the branch had brought and half were made by the repair, and 10 repairs were taken back whole. In two whole closes with a text that did not ask for it, 15 of the 26 faults that were left were a new helper with older code beside it that still did the same by hand. So the list of places comes before the helper.
- With one list of every decision and operation before the first finding, two single looks of the copy reviewers named 51 and 53 of 61 known copies in app code, against 45 and 46 without it, with no more wrong finds at the same price. The gain is on one of the two builds. The list has not been measured on tests.
- One reviewer that read only the repair, in place of the second look, named 24 of 75 and 22 of 49 of that look's finds on two builds. One reviewer for both deletions and copies in the tests named 41 of 82 copies and names that two copy reviewers had named. Neither is in this text.
- A repair broke something that a person uses in 4 of 8 repaired builds, with every test green each time.

## Result

A first whole close, with an earlier text, took 66 minutes and 35 dollars on a practice build and ended "not finished": its third look still named copies. The check after each repair found two breaks that no test saw. The full recheck of the criteria, a second judge, test runs by the repair reviewer and waits for npm took about 27 of the minutes and found nothing, so they are cut or shortened. Two more, with a later text, cost 41 and 45 dollars before their last checks. The cheaper form, still without the rule on older repeats, ran whole once on the same build: 30 dollars, 44 minutes, 54 files for 47, and ready to commit after one question. One of its repairs took out a guard that was needed; a repair reviewer found it. With every older repeat moved, that branch would have had about 137 files, hence the limit. A blind count of that run found no helper left half done, but 13 copies and names in the app code in one look, 6 of them repeats of older code. Its reviewers had named repeats of that kind in both looks, and the close left them, because that text called them no fault. The text with the limit has not run.

## Watch

-

## Back-out

Revert the commit. Nothing else reads the three new agents.
