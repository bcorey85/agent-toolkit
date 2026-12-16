---
type: "Change"
change_type: "fixed"
title: "Accept prior branch-exit credit on close-pass resume and refuse overlapping typed code launches"
description: "Accept prior matching branch-exit review credit on an unchanged work tree in plan_edit and fork_close_pass, and refuse typed /code launches in phase_start while a same-session code fork still runs on the checkout."
generated: {"by": "antigravity/gemini-4-neon", "at": "2026-12-16T00:36:34-06:00"}
seq: 1
origin: "work-count"
kind: "fix"
components: ["script/review-credit", "script/fork-close-pass", "script/plan-edit", "script/phase-start", "script/code-launch-notes", "script/code-fork-runs"]
evidence: ["tests"]
watches: []
test: "tests/scripts/test_plan_edit.py::PlanEditAndRelayCountsTests.test_tick_of_close_pass_accepts_prior_branch_exit_credit_on_resume_until_code_changes"
asked: "2026-12-16: the user ruled yes on #65 — fork_close_pass and plan_edit accept prior close-pass credit on an unchanged tree fingerprint (relayed via kiri #15916)."
queue: "65"
---

## Change

- Added `matching_branch_exit_credit` in `claude/.claude/scripts/lib/review_credit.py` (with `_is_branch_exit_row` and a `NO_CHANGE_FINGERPRINT` guard requiring the same merge-base when the code diff is empty so an older docs-only credit never carries across a moved base branch). Added `review_scope_names.py` to `CODER_GATE_LIB_MODULES` in `tests/scripts/toolkit_paths.py`.
- Updated `claude/.claude/scripts/code/plan_edit.py` on the `/close-branch` tick path only to check `review_credit.matching_branch_exit_credit(repo, base=base, target=None)` before verifying a current `close-recap.md`, removing `_current_credit` while leaving normal feature phase-end checks untouched.
- Updated `claude/.claude/scripts/lib/fork_close_pass.py` to expand `~` and resolve relative plan paths against the hook's `cwd`, accept a ticked close pass without a `/close-branch` Skill call in the resumed fork when the plan's repo holds a matching `branch-exit` credit on the live work tree (failing closed on credit-lookup errors), and still block on any open counted criteria box or any code change after credit.
- Added repo-scoped `newest_launch_is_typed(transcript, repo)` in `claude/.claude/scripts/lib/code_launch_notes.py`, `fork_running_phase_start(fork_transcript)` in `claude/.claude/scripts/lib/code_fork_runs.py`, and `same_session_fork_refusal` in `claude/.claude/scripts/code/phase_start.py` so a typed `/code` launch refuses before touching `<run folder>` whenever another same-session `Skill("code")` background fork still runs on the same checkout, without self-blocking on cross-repo typed launches or the live fork's own `phase_start.py` calls.

## Evidence

Before the change, the reproducing tests failed:
- `test_plan_edit.py::PlanEditAndRelayCountsTests.test_tick_of_close_pass_accepts_prior_branch_exit_credit_on_resume_until_code_changes` exited 2 (`lacks current branch-exit review credit`) when `phase.json` was newer than the prior `branch-exit` credit on an unchanged tree.
- `test_fork_close_pass.py::ForkClosePassTests.test_resumed_close_pass_with_prior_branch_exit_credit_passes_until_code_changes_or_box_opens` blocked on `SubagentStop` (`never ran /close-branch`) even with prior matching `branch-exit` credit and all criteria boxes ticked, and `test_credit_lookup_error_fails_closed_on_both_gates` failed open on credit lookup errors.
- `test_phase_start_forks.py::PhaseStartSameSessionForkTest.test_typed_resume_refuses_while_same_session_skill_fork_runs_and_allows_cross_repo_self_call_and_finished` failed to refuse overlapping typed `/code resume` and later failed on cross-repo and self-call recovery cases.

After the change, all pass alongside the related test files, `bash tests/lint.sh`, and `rule-anchors.sh check`.

## Result

Resumed close-pass runs whose code tree has not changed since their `branch-exit` credit can tick and hand back after updating `close-recap.md` and criteria boxes without re-running `/close-branch`, credit-lookup errors fail closed, any code edit or open criteria box still blocks, and a typed `/code` launch cannot race a still-running same-session `Skill("code")` fork on the same checkout.

## Watch

-

## Back-out

Revert the edits to `review_credit.py`, `plan_edit.py`, `fork_close_pass.py`, `code_launch_notes.py`, `code_fork_runs.py`, `phase_start.py`, `tests/scripts/toolkit_paths.py`, `tests/scripts/test_plan_edit.py`, `tests/scripts/test_fork_close_pass.py`, and remove `tests/scripts/test_phase_start_forks.py`.
