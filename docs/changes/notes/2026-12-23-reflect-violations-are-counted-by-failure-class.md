---
type: "Change"
change_type: "added"
title: "Reflect violations are counted by failure class with a reason"
description: "Each /reflect violation carries an approved failure class and a one-line reason, and reflect_rows.py counts groups by class and shows proposed class names."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-23T00:05:10-06:00"}
seq: 1
origin: "user"
kind: "fix"
components: ["script/reflect-rows"]
evidence: ["user request"]
watches: []
test: "tests/scripts/test_reflect_rows.py::ReflectRowsTest.test_approve_moves_the_violations_of_a_proposed_name_and_a_declined_one_stays_declined"
queue: ["1012", "1009"]
---

## Change

`log` and `catch` require `failure_class` and `reason` on each violation. The class is a slug from `failure-classes.json` in agent-evals, or `no-class-fits` with a proposed name and the problem with the closest class. The reason, the proposed name and that problem are stored only with the finding text switch on.

`counts` groups by class in place of the `ENGINEERING.md` section, lists proposed names, and with `--violations` lists each class's violations and reasons. New verbs: `classes` prints the list and the proposed names, `classify` sets the class of logged violations, and `approve` adds a proposed name to the list and moves its violations under it. `log`, `catch` and `list` take `--branch` to record or list a branch other than the checked-out one.

`log` and `catch` exit 2 on a violation without a class and a reason, so the `/reflect` skill has to supply both.

## Evidence

The user asked for counts that name what to fix: a section such as architecture covers both a rule written twice and code in the wrong module. A sorting by hand of 30 stored violations found classes that the section counts split or merged. `--branch` serves a review of an already merged branch.

## Result

`counts` prints one row per failure class with the outcome columns, in temporary repos.

## Watch

-

## Back-out

Revert this change. `reflect_class` rows and the added fields already written are then ignored. Classes that `approve` added stay in `failure-classes.json`.
