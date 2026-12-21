---
type: "Change"
change_type: "removed"
title: "A code phase runs no per-phase test-reviewer"
description: "A /code phase's review loop runs no reviewer and goes straight to the targeted check; the per-phase Sonnet test-reviewer is cut, and the branch-end test-reviewer in /close-branch stays."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-20T21:33:17-06:00"}
seq: 7
origin: "user"
kind: "step-removal"
components: ["agent/review-loop", "script/review-core", "agent/test-reviewer", "agent/code-fork"]
evidence: ["bench round", "work logs", "user rule"]
watches: ["cut-phase-test-reviewer-test-findings", "cut-phase-test-reviewer-test-escapes"]
test: ""
proof: ["2026-12-08-revplace-v3-end-review-plus-per-phase-sonnet-test"]
asked: "2026-12-20: asked by the user (#882)"
overlap: "The escapes watch shares review_escapes_per_review_run with reviewer-likely-bug-bar-escapes and cull-shared-helper-at-caller; it reads only the test-gap and weak-assertion classes, which the likely-bug bar does not target, and a step-removal cut is read from a work-log watch by rule, so it ships on the user's ruling and a reading names the cull watch as its overlap."
queue: "882"
---

## Change

- `claude/.claude/skills/_shared/review-loop.md` Step 2: `phase` scope sends no reviewer and goes to Step 5's check. Step 1 says the changed-test list feeds Step 2 outside `phase` scope, and Step 3 drops the phase-only reviewer prompt lines (no reviewer prompt is written in phase scope). Other scopes, the branch-exit test-reviewer and the plan's test-strategy line for it are unchanged.
- `claude/.claude/scripts/review/review_core.py` `select_reviewers`: phase scope returns no reviewers.
- `claude/.claude/scripts/lib/fork_review.py`: the code-fork gate no longer fails a phase that changed tests with no test-reviewer report after the coder, and `phase_base_problem`/`targeted_receipt_problem` return only the problem now that no caller reads the base; `lib/fork_review_transcript.py` drops the test-report tracking that only that check read, and `lib/agent_names.py` and `lib/loop_transcript.py` drop the constant and regex it alone used.
- `README.md`: the phase sequence names no per-phase reviewer.
- Reverses the per-phase half of `2026-12-08-per-phase-review-runs-the-test-reviewer-alone` and the test-reviewer check of `2026-12-12-count-a-code-fork-phase-as-reviewed-only-on-its`.

## Evidence

User ruling 2026-12-20 (#882). Revplace v3 separated end review only from end review plus the per-phase test-reviewer by one must-fix plant (8,8,8 vs 9,9,8), n=3 per arm under the bar of 8, HOLD, test-finding grader kappa 0.29. Work logs 2026-12-08..19: 90 phase runs, 42% with findings, 63 findings (44 should-fix, 2 must-fix, 17 nit), 43 fixed, from 2 repos and 10 branches.

## Result

Each /code phase that changes a test saves one Sonnet test-reviewer dispatch and its fix round. No offline reading of the cut beyond the bench above; the watches read it.

## Watch

Test-gap and weak-assertion findings per review run and review escapes of the same classes, before vs after 2026-12-20. Phase loops now log no reviewer findings, so read the findings watch at branch exit (scope `branch-exit`) per branch. Reopen the cut if branch-exit test-gap findings per branch rise materially.

## Back-out

Revert this branch: `select_reviewers` returns `["test-reviewer"]` for phase scope when a test changed, review-loop.md Step 2 sends it again, and the fork-review test-report check comes back.
