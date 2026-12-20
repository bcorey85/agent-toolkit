# agent-evals #832: Fix churn resets at a Collapse commit

- **Status**: Accepted
- **Ticket**: [agent-evals#832](https://github.com/bcorey85/agent-evals/issues/832)
- **PR**: `(pending)`
- **Date**: 2026-12-20
- **Reversibility**: two-way door — the reset rule lives in one module and changes no stored data

## TL;DR

Fix churn now resets a file's count at a non-merge commit whose subject starts with `Collapse`, as well as at a `collapse/<name>` merge. A collapse that needs no change records itself as an empty `Collapse <path>: ...` commit. The rule reads git only, so the core primitive stays free of GitHub and queue reads.

## Problem

`fix_churn.collapse_times` reset a file's fix count only at a merge named `Merge ... into collapse/<name>`. Two real collapses never reset. agent-evals #650 landed as the single-parent commit `293c6d05`, so `bin/build_changes.py` still counted 10 fixes. #651 closed with no change because `bin/tao_scoreboard.py` was already under the line limit, so no commit exists and its 5 fixes stayed counted.

The stale counts feed `merge_gate.py`'s collapse check, `concentration.py`, `review_loop_plan.py`, `file_growth.py` and agent-evals' dashboard and intake churn gate. A file that was already collapsed kept refusing branches and showing up as a collapse candidate.

## Decision

A file's reset time is the newest of two git signals. One is a `collapse/<name>` merge, which resets every file its branch changed. The other is a non-merge commit whose subject starts with `Collapse`, which resets every file the commit touches and every path its subject names. Both git reads use one `commit_log` helper in `claude/.claude/scripts/lib/fix_churn.py`, and the `Collapse` read is prefiltered with `--grep=^Collapse`.

A collapse with no change records itself with `git commit --allow-empty -m "Collapse <path>: already under the line limit"`. An empty commit touches no file, so the path has to be in its subject. Every consumer calls `fix_commit_counts`, so all of them read the new count.

## Alternatives rejected

- **Reset when a collapse queue item closes** (the ticket's first proposal): this needs GitHub or queue reads inside a core primitive, which TAO.md principle 2 forbids. It would also make the count depend on the network and on the queue's state.
- **A `Collapses: <path>` trailer in the commit body**: it is more precise, but `293c6d05` and other commits that already landed carry no trailer, so it would not fix case 1 without rewriting history.
- **Rule case 2 out of scope**: an empty commit is one git command and needs no new code beyond reading subject paths, so leaving tao_scoreboard.py flagged for good costs more.

## Assumptions

- Valid while collapse commits keep a subject that starts with `Collapse`. Revisit if a squash merge renames them to a PR title that does not.
- Valid while no ordinary commit starts its subject with `Collapse`. Revisit if a false reset hides a churned file.
- Valid while subject paths are written repo-relative, like `bin/x.py`. A bare file name resets no path.

## Watch out for

- No flow tells a collapse lane to make the empty commit. The orchestrating session ruled on 2026-12-20 not to add skill prose for one sighting.
- The #651 empty commit still has to be made on agent-evals master. Until then `bin/tao_scoreboard.py` stays at 5.
- Any `Collapse ...` subject resets the files it touches and names, even when it was not a real collapse.
