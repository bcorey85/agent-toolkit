---
type: "Change"
change_type: "fixed"
title: "A review run moves its old files aside before it writes"
description: "/review, /review findings= and the inline close loop move an earlier run's state and stop files aside with write_stop.py --start, and /review keeps its state in its own file."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-23T04:51:19-06:00"}
seq: 4
origin: "hillclimb"
kind: "procedure-rule"
components: ["skill/review-run", "skill/review-findings", "skill/close-branch", "script/write-stop", "script/stop-file-names"]
evidence: ["hillclimb item 1007", "count over 322 code-fork transcripts of seven days"]
watches: []
test: "tests/scripts/test_write_stop.py::WriteStopTests.test_start_moves_a_review_runs_files_and_never_a_code_phases"
proof: ["2026-12-23: four subagents each followed the new text in a throwaway repo: a fresh /review beside a paused /code phase moved its two old files and left the phase's review-loop.md and stop.md as they were; a findings= start did the same; a fresh close loop kept the paused pass's ask in close-review-loop.prev.md and named the file in its recap lines; a resume of a /review paused before this change picked the old review-loop.md. No Write was refused."]
queue: ["1007"]
---

## Change

`code/write_stop.py --start <file> [<file>]` renames a review run's own old files to their `.prev.md` names and prints each move. It refuses any other name, `review-loop.md` and `stop.md` above all, and then moves nothing. `lib/stop_file_names.py` holds the pairs.

`/review` writes `review-run-loop.md` in place of `review-loop.md`, which belongs to a /code phase. The name is in `REVIEW_STATE_FILES`, so a /review counts as a review in the resume gate, and a new phase moves it aside, as before.

`claude/.claude/skills/review-run/SKILL.md`, `claude/.claude/skills/review-findings/SKILL.md` and the inline loop of `claude/.claude/skills/close-branch/SKILL.md` run `--start` before the first write, never on a resume of pending asks. `/review resume` reads the old `review-loop.md` only when no `review-run-loop` file exists, so once a /review has run under this change, its resume never reads a /code phase's asks. Before that, the fallback can still read a paused phase's file, as it did before.

The text that named the deleted `review_launch` as the mover of `review-stop.md` is replaced.

## Evidence

The Write tool refuses an existing file the fork has not read. In the seven days to 2026-12-23, 41 of 322 code-forks hit that on an old run-folder file; each cost a failed Write and a read. A /review also wrote over a paused phase's state file.

## Result

See the proof. The trials stopped before the review loop, so they show the start and the resume choice, not a whole review.

## Watch

One older copy is kept: a second fresh start replaces the first one's `.prev.md`.

## Back-out

Revert this change. A /review paused under it then needs a fresh /review.
