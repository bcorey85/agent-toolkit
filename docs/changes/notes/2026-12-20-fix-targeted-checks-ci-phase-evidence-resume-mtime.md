---
type: "Change"
change_type: "fixed"
title: "Fix targeted checks, CI phase evidence, resume mtime, and plan-less verifier credit"
description: "Accept green CI for deferred targeted phase checks, preserve phase.json mtime on unchanged resume, rebase Django and Ruff paths from wrapper working directories, and record plan-less GitHub issue verifier credit without writing 00-ticket.md."
generated: {"by": "antigravity/gemini", "at": "2026-12-20T16:10:20-06:00"}
seq: 8
origin: "session-report"
kind: "fix"
components: ["skill/code", "skill/review", "skill/close-branch"]
evidence: ["session-report"]
watches: []
test: "tests/scripts/test_plan_edit.py::PlanEditAndRelayCountsTests::test_deferred_targeted_evidence_requires_green_ci_and_unchanged_tree"
queue: ["829", "844", "850", "866"]
---

## Change

- Marked deferred targeted-check evidence rows with `deferred_to_ci` in `full_check_targeted.py` and `full_check_receipt.py`, accepting them for `record-phase` and `plan_edit.py tick` only when GitHub CI is green on the unchanged checked tree.
- Preserved `phase.json` (and its mtime) in `phase_start.py` when `--resume` continues the same run, plan, phase, and base so pre-stop phase credit is not invalidated on unchanged resume.
- Resolved `manage.py`, Django test labels, and Ruff `{files:.py}` paths relative to the wrapper working directory (`env -C`, `uv run --directory`, `poetry -C`) in `launched_command.py`, `django_manage.py`, `gate_commands.py`, and `coder_gate_commands.py`, while preserving root runs and `uv --project`.
- Allowed `verifier_rows.py` to resolve GitHub issue refs directly without writing `00-ticket.md` into the repo, including issues without a criteria heading, so verifier and loop credit record cleanly.
- Patched `sys.stdin` in `tests/scripts/test_comment_bloat_gate.py`'s crash test so it passes under pytest capture and `full_check.py`.

## Evidence

Reproduced all four failures and verified with targeted unit tests across `test_comment_bloat_gate.py`, `test_gate_commands.py`, `test_coder_gate_commands.py`, `test_verifier_rows.py`, `test_verifier_rows_inputs.py`, `test_plan_edit.py`, `test_phase_start.py`, `test_full_check_receipt.py`, and `test_full_check.py`.

## Result

Targeted checks and loop credit succeed under `suites-on-github` with green CI, unchanged `/code` resumes tick without redundant checks, directory-changing Django launchers run scoped tests and Ruff on the real paths, and plan-less GitHub issues record verifier credit cleanly.

## Watch

-

## Back-out

Revert the branch commits; each script returns to its prior behavior.
