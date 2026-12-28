---
type: "Change"
change_type: "fixed"
title: "A review run can write its stamped findings files when Write is refused"
description: "write_stop.py writes the stamped seeded-findings and loop-end files into the run folder of --repo, and the fork runner names it as the fallback for a refused Write."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-28T13:39:33-06:00"}
seq: 26
origin: "session-report"
kind: "fix"
components: ["shared/review-fork-run"]
evidence: ["code read"]
watches: []
test: ""
queue: "1096"
---

## Change

- `write_stop.py` takes `--repo` on a write and accepts `seeded-findings-<stamp>.json` and `loop-end-<stamp>.json`. It still refuses a path or any other name.
- The two name prefixes moved to `lib/stop_file_names.py`, shared with `fix_loop_end.py`.
- `_shared/fork-runner.md` § Run folder names `write_stop.py` for a refused Write.

## Evidence

In a session isolated in a linked worktree, both Write and the fork write hook refused the run folder, so the findings run stopped before seeding.

## Result

A findings run has a way to write its files there.

## Watch

Nothing.

## Back-out

Revert the commit.
