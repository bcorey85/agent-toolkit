---
type: "Change"
change_type: "added"
title: "Reflect violations are counted by failure class with a reason"
description: "Each /reflect violation carries an approved failure class and a one-line reason, and reflect_rows.py counts groups by class and shows proposed class names."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-23T00:05:10-06:00"}
seq: 1
origin: "user"
kind: "procedure-rule"
components: ["skill/reflect", "script/reflect-rows", "skill/audit"]
evidence: ["user request"]
watches: []
proof: ["2026-12-23: three subagents each followed the new /reflect text in a throwaway repo; on an open branch the run logged a duplicated rule under same-rule-twice; on a merged branch step 1 found the base before the merge and the run reviewed the branch's own file; where no class fits, the run read `classes` and reused the proposed name already logged"]
test: "tests/scripts/test_reflect_rows.py::ReflectRowsTest.test_approve_moves_the_violations_of_a_proposed_name_and_a_declined_one_stays_declined"
queue: ["1012", "1009"]
---

## Change

`log` and `catch` require `failure_class` and `reason` on each violation. The class is a slug from `failure-classes.json` in agent-evals, or `no-class-fits` with a proposed name and the problem with the closest class. The reason, the proposed name and that problem are stored only with the finding text switch on.

`counts` groups by class in place of the `ENGINEERING.md` section, lists proposed names, and with `--violations` lists each class's violations and reasons. New verbs: `classes` prints the list and the proposed names, `classify` sets the class of logged violations, and `approve` adds a proposed name to the list and moves its violations under it. `log`, `catch` and `list` take `--branch` to record or list a branch other than the checked-out one.

`log` and `catch` exit 2 on a violation without a class and a reason, so `/reflect` supplies both.

`claude/.claude/skills/reflect/SKILL.md`: step 1 finds the base of a merged branch from the merge commit that took it in, and never ends on an empty diff while the branch has commits. Step 4 gives each violation a class and a reason found by evidence, or `not known`. Steps 5 and 6 carry both. `claude/.claude/skills/audit/review.md` also leaves out `kind=reflect-class` rows.

## Evidence

The user asked for counts that name what to fix: a section such as architecture covers both a rule written twice and code in the wrong module. A sorting by hand of 30 stored violations found classes that the section counts split or merged. `--branch` serves a review of an already merged branch.

## Result

On copies of the real row files, `counts` went from 30 unclassed violations to classes of 10, 5, 4, 3, 3, 2, 2 and 1, with the same fixed, declined and open totals.

Three trial runs of the `/reflect` text, one each: every run found the right base, logged once with a class and a reason, and wrote `not known` where the repo held no evidence. The merged-branch run found a base where the old text found an empty diff. They show that the steps run, not how often a session follows them.

## Watch

-

## Back-out

Revert this change. `reflect_class` rows and the added fields already written are then ignored. Classes that `approve` added stay in `failure-classes.json`.
