---
type: "Change"
change_type: "added"
title: "A lane can read the merge gate's checks early, and a sleep on a self-reporting run is refused"
description: "A new lane check prints the merge gate's static checks before a lane reports done, and the main session can no longer sleep and then read a running landing or test run."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T20:57:00-06:00"}
seq: 11
origin: "hillclimb"
kind: "fix"
components: ["script/lane-check", "script/merge-gate", "script/wait-loop-gate"]
evidence: ["census"]
watches: []
test: "tests/scripts/test_wait_loop_gate.py::WaitLoopGateTest.test_main_session_sleep_for_a_running_landing_run_denied_until_its_exit_notice"
queue: ["978", "977"]
---

## Change

`tools/lane_check.py <lane worktree>` prints every static check of the merge gate except `verify-branch`. It writes nothing to the collapse queue, and it pulls, merges and pushes nothing. A failed `excluded` check that read the protected paths names files for the orchestrating session and is not a lane failure; one that could not read them is a failure. `tools/merge_gate.py` takes its check list from the same function, so a landing runs the same checks in the same order.

`gates/wait_loop_gate.py` refuses a foreground main-session call that only sleeps and then reads the output of a landing or test background run that is still going, using the new `lib/background_runs.py`. Headless sessions and background watchers pass.

## Evidence

census: four landings were refused at the merge gate for reasons a lane could have fixed earlier, and each cost a rework and a new run. In other calls the session slept, watched or tailed a run that reports its own exit.

## Result

Run on #955 as it stood when it was refused (lane head 937fa746, master 476124df, in a scratch clone), `lane_check.py` prints `collapse: FAIL` for `tests/scripts/test_targeted_review_check.py`, +16 net lines on 813, and exits 1. It lists two protected files under `excluded` as not a lane failure.

A replay of the 93 foreground main-session calls of 30 days that slept and then named a running task newly refuses 14. All 14 were judged right: each read a landing or test run that had not reported its exit.

A wider form, which also refused calls with a loop or other statements, refused 12 more. At least 3 were wrong: one loop waited for another suite's log, one for a line merge_gate prints before it exits, and one sleep for a different GitHub job. A gate cannot see what such a sleep waits for, so those calls pass. So do a run behind an unknown script such as `sh bin/test_all.sh`, which may never end, a path in a shell variable, and `sh -c` text.

## Watch

-

## Back-out

Revert this change.
