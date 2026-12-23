# #660: Phase credit survives failures that already fail on base

- **Status**: Accepted
- **Ticket**: agent-evals #660
- **PR**: [agent-toolkit#21](https://github.com/bcorey85/agent-toolkit/pull/21)
- **Date**: 2026-12-14
- **Reversibility**: two-way door — reverting the targeted runner's base-run step restores the old refusal; the store is a cache.

## TL;DR

A `/code` phase whose targeted check fails only on unittest-format failures that fail the same way on the base commit now earns phase credit. The targeted check runs that one failing command once in a temporary worktree of the base commit and matches failures test by test, with no line numbers. A resume that would repeat the last stop with nothing changed must name the one step that clears it, and the resume after that ends at once.

## Problem

Phase credit reads only the targeted check's completion row, which `full_check_targeted.run_targeted_steps` writes only when every step passes. In the t4 run of the Django eval, four tests already failed on the base commit, so every targeted check exited 1, no completion row was written, and phases 3 to 9 were coded but never ticked across 43 resumes.

The former base-failure proof (#351, `outside_dependencies`), replaced on 2026-12-22 by the per-test comparison (see Assumptions), compared whole reports and served branch credit. It never matched once a phase added tests (`Ran N` changes) or shifted line numbers. The t4 diff moved every failing frame by three lines. Each resume then wrote the same stop in new words, so nothing named the loop.

## Decision

When a targeted test step fails (unittest or Django read its printed report; pytest, vitest and jest run again with a report flag), `review/base_failure_run.py` makes a temp worktree of the base commit. It links the command's named git-ignored folders and every ignored `node_modules` of the checkout (`review/base_environment.py` `link_packages`), and runs the command once, without the named test files the base lacks. The worktree is always removed and pruned. When the checkout has other ignored files and that run would excuse the failure, the command runs once more on the base with a copy of them (`review/base_environment.py` `copy_ignored`), and the failure is excused only when this run fails the same way too. Results go to `full-check/base-failures.jsonl`, keyed by (base, command, environment digest), the second run's row also by a digest of the copied files. The step is excused when every head failure block has an identical base block: same kind and test id, same final exception lines, and same in-checkout frames as path, function and source text (with UUIDs and `at 0x...` addresses masked in the exception lines and frames, as `mask_random_values` in lib/failure_report.py does). The check then prints `pre-existing failure: <sha>`, exits 0, and records `base_failures` on the completion row, so `plan_edit.py tick` accepts the phase from that row unchanged.

A `/code` resume whose new stop repeats the previous `To go on:` line, at the same HEAD, work tree and plan file, has its stop.md Write denied once until the stop carries `Repeat stop: <step>`. The next resume of that stop with nothing changed exits 3 from `phase_start.py --resume` and dispatches no coder.

## Alternatives rejected

- **Widen #351's whole-report match to Django.** `Ran N` and line numbers change whenever a phase adds tests, and the targeted path writes no receipt, so t4 would stay stuck.
- **Let a session build the base checkout and pass it in.** A session told to make no base worktree stays stuck, and a dirty main checkout (as in t4) cannot supply a clean base.
- **A ruled-failure path (a Plan Deviations line or a phase-credit flag).** It is not a clean base run, and no parser checks who wrote the ruling, so it becomes a credit bypass.
- **Match on test id plus exception line only.** An edited failing assertion with the same message would pass.
- **Key the store by (base, command) only.** A row run under another environment can excuse a failure that is not pre-existing. Seen on a t4 clone: a plugins-off base row would have been reused for a plugins-on run.

## Assumptions

- The eval rigs' test steps are unittest-format; pytest, vitest and jest reports are read from each runner's report file (`lib/failure_report.py` `read_report`), so revisit if one of those reports stops naming each failed test.
- Branch credit uses the same per-test comparison. On 2026-12-22 the user approved that review credit may excuse a test that already failed the same way on the base, in every kind of repo. That replaces the #351 whole-report `outside_dependencies` proof, which covered only flat unittest checkouts.
- Valid while one extra run of a failing command per (base, command, environment) is cheap next to a stalled phase.
- Revisit if sessions start setting a rotating environment variable for every check, which would force a base run each time.

## Watch out for

- **Hidden break:** a new break after an assertion that already fails on base, in the same test, stays hidden from phase credit and from branch credit.
- **No credit split:** the phase check, the whole check and the close compare the same way. The whole check still exits 1 and never writes a passing receipt, and branch credit is lost when the code changes after it.
- **Ignored files:** an excused failure has to fail the same way on the base both without and with a copy of the git-ignored files. A failure that needs one and is old is refused when the base run without them differs (queued 2026-12-14). Over 1 GB of them, nothing is compared.
- **Destructive teardown:** `git worktree remove --force` runs on a recorded, toolkit-owned path. A bug in that path's derivation would remove the wrong tree.
- **Model judgment:** the step a `Repeat stop:` line names is the model's guess.
- **Old rows:** a store row with no environment digest is read but never reused.
