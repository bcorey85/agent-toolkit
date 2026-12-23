---
type: "Change"
change_type: "changed"
title: "Move the command scan out of check_scope.py"
description: "A split with no behavior change moves the scan of a whole command line from check_scope.py into lib/check_scan.py."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T15:14:03-06:00"}
seq: 7
origin: "work-count"
kind: "fix"
components: ["script/full-check", "skill/code"]
evidence: ["issue #963"]
watches: []
test: ""
asked: "2026-12-22T15:14:02-06:00: the user said to work through every open non-bench queue item"
queue: "963"
---

## Change

A split with no behavior change. `lib/check_scope.py` keeps the questions about one step's words. The scan of a whole command line through folders, docker calls and make recipes moves to `lib/check_scan.py`. The reader of the test files that a command names moves to `lib/named_test_targets.py`, and the reader of a leading Django step to `code/django_manage.py`. Callers import runner facts from `lib/check_runners.py` where `check_scope.py` only passed them on, except `TEST_RUNNER_SCRIPT`, `MANAGE_TEST_VALUE_OPTIONS` and `PACKAGE_MANAGERS`: `check_scope.py` still passes those three on, and some callers still read them through it.

Four functions are gone. `gate_commands.scoped_clippy_commands` had no caller but its tests. `check_scope.runs_cargo_clippy` parsed words again that its caller already had; `step_runs_cargo_clippy` reads those words. `memory_cap_scope.is_rewritable_test_run` only said whether `capped_command` gives a command, so the hook now calls that once. `check_scope.test_root_directories` only forwarded to `pytest_config.configured_test_roots`.

The orchestrating session ruled on these test changes on 2026-12-22. Deleted with `scoped_clippy_commands`: `test_scoped_clippy_lints_examples_benches_and_build_scripts_as_their_own_targets` and `test_scoped_clippy_merges_the_targets_of_one_crate_into_one_run`. Moved to the function that production calls, with the same inputs and answers: `test_filtered_runs_cargo_clippy_checks_and_targets`, `test_rewritable`, `test_not_rewritable`, `test_a_blocked_command_the_pilot_passes_is_never_rewritten` and `test_a_flagged_command_naming_every_test_root_of_its_flag_folder_reads_as_whole`. The bench script `bash_ast_bench.py` loses its `runs_cargo_clippy` probe.

## Evidence

`check_scope.py` had 800 lines, the limit of the merge gate's collapse check, so the next branch to grow it could not land.

## Result

`check_scope.py` has 498 lines and `check_scan.py` 242. Over 1,013 commands, 199 of them written by hand and the rest taken from the existing tests, every reader gives the same answer as before. The import time of the coder gate and of the memory cap hook did not grow.

## Watch

-

## Back-out

Revert the commits.
