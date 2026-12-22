---
type: "Change"
change_type: "fixed"
title: "A phase check runs locally with suites on GitHub, and starts no whole suite"
description: "The targeted phase check no longer leaves its commands to CI, and a package.json script that runs a whole suite is left out of it."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T11:12:20-06:00"}
seq: 4
origin: "session-report"
kind: "fix"
components: ["script/full-check", "skill/code"]
evidence: ["issue #944"]
watches: []
test: "tests/scripts/test_targeted_review_check.py::TargetedReviewCheckTest.test_a_package_script_that_hides_a_whole_suite_is_left_out_while_the_changed_test_runs"
asked: "2026-12-22T13:50:00Z: the user picked the /code phase and close bugs to fix, #944 among them, from a list that described each one"
queue: "944"
---

## Change

The whole-suite reader that phase checks and the close share now reads the body of a package.json script that npm, pnpm, yarn or bun runs, with its pre and post scripts, through nested script and make calls. The call's file arguments reach only the last command of the body. A body step counts as whole only when it runs tests, so a type check, lint or build script still runs. A runner called by its path counts as the runner. A call that picks workspaces, or names a folder in a form the reader does not resolve (`pnpm --filter`, `-r`, `yarn workspace`, `npm -w`, `--cwd=`), has the script of that name read in every tracked package.json, and counts as whole when any of them runs a whole suite. `node --test`, `ava` and `playwright test` with no test file count as whole.

`full_check.py --targeted` no longer reads the suites-on-GitHub setting: it runs every command that is left. `plan_edit.py tick` and the review driver no longer accept a row marked as deferred to CI, green CI or not. The close, the full check, review credit and landing keep their rules.

Limits: the body of a shell script file such as `tests/lint.sh` is not read. The tests of one Rust crate or one Go package may still run locally. Script forms that are still misread, so a whole suite could start: an unknown package manager flag with a separate value before the script name (`pnpm --color never -r test`), and npm's attached `-w<name>`. A runner that no table names is not seen as a test run. A list flag of jest at the end of a script, and a folder flag that the table does not list, leave the changed test out of the phase check.

## Evidence

Issue #944: with the setting on, the phase check deferred every command to CI, tick refused that evidence until CI was green, and /code never commits, so no phase could be ticked.

## Result

With the setting on, a phase ticks from its own local check. In a scratch repo, a type-check script that calls a whole jest run is left out while the changed test file runs.

## Watch

-

## Back-out

Revert the commit; the phase check defers to CI again.
