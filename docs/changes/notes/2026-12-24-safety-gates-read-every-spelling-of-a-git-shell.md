---
type: "Change"
change_type: "fixed"
title: "Safety gates read every spelling of a git, shell and folder option"
description: "Gates share one list each of git options, shells and package folder flags, so no spelling slips past."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T07:41:16-06:00"}
seq: 1
origin: "user"
kind: "fix"
components: ["script/bash-safety-gate", "script/check-scope", "script/merge-gate"]
evidence: ["reproduction"]
watches: []
test: "tests/scripts/test_criteria_dry_run.py::SkipTest.test_skip_takes_the_check_number_under_a_dotted_phase_id"
---

## Change

- The Bash safety gate reads git's `--attr-source` option, so `git --attr-source HEAD push --force` is refused.
- One shell list, `launched_command.SHELL_INTERPRETERS`, replaces the copies, so `dash tests/run.sh` gets the memory cap.
- `pnpm --dir web test` and the `=` forms read as `pnpm -C web test` does. The repeat-run cap and the close check stay at least as strict.
- The files whose changes need the user now include `merge_gate_paths.py`, `merge_gate_state.py` and `owner_lines.py`.
- Cutting a deleted test file from a check command keeps its quoting and redirects.
- `criteria_dry_run.py --skip N` picks the right check under a phase id with a dot.

## Evidence

A whole-repo `/reflect` audit. The `--attr-source` gap was shown through the live gate.

## Result

Given as text, `pnpm --dir web lint`, `pnpm --dir=web lint` and `pnpm -C web lint` get the same coder gate refusal. 24 covering test files pass.

## Watch

-

## Back-out

Revert the commit.
