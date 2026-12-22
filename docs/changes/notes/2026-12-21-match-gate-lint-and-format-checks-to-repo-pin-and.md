---
type: "Change"
change_type: "fixed"
title: "Match gate lint and format checks to repo pin and declared lint command"
description: "Skip pre-commit fallback ruff format --check with a printed warning when no local Ruff matches the repo pin, and honor repo lint scripts, Makefile lint targets, and plan-listed lint commands in gate_commands.py and check_discovery.py."
generated: {"by": "agy/gemini-neon-medium", "at": "2026-12-21T22:02:26-06:00"}
seq: 9
origin: "session-report"
kind: "fix"
components: ["script/format-files", "script/gate-commands", "script/check-discovery"]
evidence: ["issue-919"]
watches: []
test: "tests/scripts/test_format_files_lint.py::PreCommitFallbackFormatPinTest.test_pre_commit_fallback_skips_unmatched_ruff_format_and_runs_matched_pin_with_preview"
queue: "919"
---

## Change

- `lib/format_files.py`: `ruff_binary` adds `allow_fallback`; `pre_commit_fallback_problems` requires a pin match for `ruff format --check` and prints `skipping format check` to stderr when no local Ruff matches the pre-commit rev, while keeping read-only PATH Ruff lint.
- `code/lint_commands.py`: new module owning lint-command selection (`repo_lint_script`, `makefile_lint_command`, `ruff_check_command`, `python_lint_command`, `discovered_python_lint_command`, and `listed_lint_commands`).
- `code/gate_commands.py`: delegates Python and listed lint-command selection to `code/lint_commands.py` and cargo detection to `lib/check_scope.py`, removing the `is_toolkit_checkout` special case and reducing `gate_commands.py` below its master line count.
- `code/check_discovery.py`: delegates Makefile `lint`, repo lint script, and ruff discovery to `code/lint_commands.py`.
- `lib/check_scope.py`: adds `runs_cargo` beside `runs_cargo_clippy` for `gate_commands.py` and `lint_commands.py`.

## Evidence

Issue #919: two 2026-12-21 sightings where fallback `ruff format --check` ran system Ruff against a pinned repo and where the coder hand-back gate ran plain `ruff check` instead of the repo's lint script (which enforces C901).

## Result

An unmatched Ruff pin skips `ruff format --check` with a stderr warning and produces no false format failure; a function over C901 in agent-toolkit fails the hand-back lint (`bash tests/lint.sh <file>`).

## Watch

-

## Back-out

Revert the commit on `format_files.py`, `gate_commands.py`, `check_discovery.py`, and remove `lint_commands.py`.
