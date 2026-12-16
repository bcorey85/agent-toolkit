---
type: "Change"
change_type: "fixed"
title: "Targeted phase checks run repo pre-commit hooks on changed files"
description: "full_check.py --targeted runs configured pre-commit hooks on changed files (with ruff fallback when pre-commit is unavailable), restoring hook-rewritten files and failing so fix passes resolve format or lint drift before commit."
generated: {"by": "agy/gemini", "at": "2026-12-15T23:37:00-06:00"}
seq: 9
origin: "work-count"
kind: "fix"
components: ["script/full-check", "script/format-files"]
evidence: ["work incident", "reproduction"]
watches: []
test: "tests/scripts/test_targeted_review_check.py::TargetedReviewCheckTest.test_targeted_check_runs_pre_commit_on_changed_files_when_configured"
queue: "760"
---

## Change

Wired repository pre-commit checks into the targeted phase-end check runner (`review/full_check_targeted.py`, `review/full_check.py`, `lib/pre_commit_format.py`, `lib/format_files.py`):

- `pre_commit_format.pre_commit_runner` discovers `pre-commit` from the repo's project venvs, `PATH`, or `INSTALL_PYTHON` recorded in the repo's pre-commit git hook (expanding `core.hooksPath` with `--path`, unquoting with `bash_ast`, and verifying `import pre_commit`).
- `full_check_targeted._run_pre_commit_step` runs `<runner> run --files <changed>` with `check_only=True` on `full_check.run` (so changed filenames like `manage.py` or `test-data.json` are never misclassified as an unverified test run). Before running, it snapshots regular files, symlinks, modes, and dirty worktree files and restores any hook mutations (including mode changes, deletions, and extra clean tracked files) inside a `finally` block so the check never leaves the tree mutated and fails with exit 1 when hooks modify files.
- When `.pre-commit-config.yaml` exists but `pre-commit` is unavailable, `format_files.pre_commit_fallback_problems` runs non-mutating `ruff check` and `ruff format --check` honoring hook `files:`/`exclude:` rules and `ruff-pre-commit` version pins, respecting the shared check deadline.

## Evidence

Work incident where `/code` phases and findings-only fix passes passed targeted checks without running repo pre-commit hooks, allowing ruff and format failures to surface at commit; reproduced with failing-first targeted check cases.

## Result

Targeted checks in repos with `.pre-commit-config.yaml` fail on pre-commit lint or formatting drift on changed files without mutating the working tree, and pass cleanly when hooks pass even on diffs with no test files.

## Watch

-

## Back-out

Revert the commit; no repo configuration files or skill prompts were modified.
