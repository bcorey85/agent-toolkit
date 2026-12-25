---
type: "Change"
change_type: "fixed"
title: "The planning dry run leaves a command in a note alone"
description: "The dry run and the plan check take an item's own command, never one that a note in brackets names."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T09:50:45-06:00"}
seq: 9
origin: "session-report"
kind: "fix"
components: ["script/criteria-dry-run", "script/plan-check"]
evidence: ["reproduction"]
watches: []
test: "tests/scripts/test_criteria_dry_run.py::NotedCommandTest.test_a_command_that_a_note_in_brackets_names_is_not_run"
---

## Change

`criteria_dry_run.py` ran the first command it knew anywhere in an item. For

- `(needs`, a backticked `docker compose up -d`, `)`, a dash and the test command

it started the containers and never ran the test. With a note that deletes or resets, it would have done that. Now a round bracket that holds a command beside other words is a note, and its command is never picked. A command alone in its bracket still counts as the item's own.

`plan_check.py` picks commands with the same function, so it now refuses an item whose only command stands in a note, and says to write it outside the brackets.

## Evidence

reproduction: a real planning run printed `CHECK 1.6 RED rc=1 docker compose up -d` for an item with its own test command.

## Result

Over 7,391 real plan items, six get another command or none:

- One now runs its own command. Before, it ran a second one that its result note names.
- Two items about a CI run and one with an example in brackets get none, so the plan check asks for a command outside the brackets.
- Two are the same step of prose, which has no check command of its own before or after the change.

The new test fails on the old code: `git clean` in a note deleted a file that was not committed.

## Watch

-

## Back-out

Restore `lib/plan_automated_items.py` from release 2.2.0, and delete the new test.
