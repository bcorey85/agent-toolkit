---
type: "Change"
change_type: "fixed"
title: "A command that a check's description quotes is not run"
description: "The dry run, the plan check and the gate commands take the command after the dash, never one that the words before it quote."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T10:52:29-06:00"}
seq: 12
origin: "session-report"
kind: "fix"
components: ["script/criteria-dry-run", "script/plan-check"]
evidence: ["reproduction"]
watches: []
test: "tests/scripts/test_criteria_dry_run.py::NotedCommandTest.test_a_command_that_the_description_quotes_is_not_run"
---

## Change

A check is written as words, a dash and its command. The shared reader took the first command it knew anywhere in the item. For "after", a backticked `npm run build`, "both files name the same exports", a dash and a `diff`, it ran the build and never the `diff`. A quoted command that deletes or resets would have run too.

Now the words before a dash are left out when a command stands right after that dash. An item that opens with its command, or has no command right after a dash, is read as before. The change is in `verification_item` of `lib/plan_automated_items.py`, which every reader of a plan's checks calls.

## Evidence

reproduction: the new test fails on the old code, where `git clean` in a description deleted a file that was not committed.

## Result

Over 7,391 saved plan items none gets another command. In a second set of 1,271, from 206 saved plan files, one does: the `npm run build` item above, which now runs its `diff`.

One form stays as it was: an item with several commands after its dash runs only one of them.

## Watch

-

## Back-out

Take `without_description` and its call out of `lib/plan_automated_items.py`, and delete the new test.
