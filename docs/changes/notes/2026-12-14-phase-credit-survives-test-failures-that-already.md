---
type: "Change"
change_type: "fixed"
title: "Phase credit survives test failures that already fail on the base commit"
description: "A phase whose targeted check fails only on unittest-format tests that fail the same way on the base commit now earns phase credit."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-14T17:25:19-06:00"}
seq: 3
origin: "bench"
kind: "procedure-rule"
components: ["agent/review-loop"]
evidence: ["census"]
watches: []
test: "tests/scripts/test_plan_edit.py::PlanEditAndRelayCountsTests.test_tick_accepts_phase_whose_only_test_failure_already_fails_on_base"
proof: ["2026-12-14: full_check.py --targeted on a scratch repo whose only test already failed on base printed pre-existing failure: e80dbe881a6614a887eebafd75f82bcb25337969 and exited 0; with the head assertion changed it exited 1 naming FAIL: test_value (test_app.AppTest.test_value), and record-phase exited 1.", "2026-12-14: on a scratch repo, a code-fork stop.md Write repeating stop.prev.md's To go on: line after phase_start.py --resume with nothing changed was denied with the repeat text; the same Write with a Repeat stop: run X line passed on its first try; resuming that stop with no change exited 3 and left stop.md in place; after new run-notes text the resume exited 0."]
queue: "660"
---

## Change

The targeted check runs a failing unittest or Django test step once on a temporary worktree of the base commit and compares the failures test by test. When every failure also fails the same way there, the step is excused, the check exits 0 with a `pre-existing failure: <commit>` line, and the completion row records the match so `record-phase` and `plan_edit.py tick` work as before. pytest steps are not covered. `claude/.claude/skills/_shared/review-loop.md` reports a `pre-existing failure` line but never counts it as a failed check. The base run happens once per base, command and environment; a stored row from another environment, or an old row with no environment digest, is not reused and a fresh base run is made.

A /code resume that changed nothing and would write a stop ending on the previous stop's `To go on:` line is denied once, until the stop carries `Repeat stop: <the one step that clears it>` above that line. The next resume of such a stop, with the same HEAD, the same work tree and no new feedback, ends at once with that stop (`phase_start.py --resume` exits 3) and dispatches no coder. `claude/.claude/skills/code/SKILL.md` carries the `Repeat stop:` rule and the exit-3 handling.

## Evidence

Run 13 of the t4 task: phases 3 to 9 were coded but never ticked, across 43 resumes, because the targeted check failed on tests that already failed on the base commit and wrote no completion row.

## Result

`test_tick_accepts_phase_whose_only_test_failure_already_fails_on_base` failed before the change (the targeted check exited 1) and passes now: the check exits 0, `record-phase` exits 0 and the phase ticks, in a diff that moves the failing test's line numbers.

## Watch

The environment digest leaves out only volatile shell variables (shell position variables such as PWD and OLDPWD, and terminal or session ids; see `VOLATILE_ENV_NAMES`); any other variable that differs between runs, such as a changing token, forces a fresh base run each time.

The base run uses a fresh worktree, so git-ignored files in the head's work tree (such as config files a test run generated) are missing there; when they change test results the step is refused, never wrongly excused.

A new break after an assertion that already fails on base in the same test stays hidden. Failing pytest steps still stall the phase. Phase credit and branch credit now differ: the close check still exits 1 on the same failure.

## Back-out

Revert the change to restore the refusal for every failing targeted step.
