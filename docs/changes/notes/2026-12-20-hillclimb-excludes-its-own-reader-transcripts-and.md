---
type: "Change"
change_type: "fixed"
title: "Hillclimb excludes its own reader transcripts and review brief drops dead phase lines"
description: "Hillclimb check and list --run exclude the run's own reader subagents and subagents whose first conversation row is after until; reviewer_brief drops dead phase lines."
generated: {"by": "agy/gemini-neon", "at": "2026-12-20T22:58:02-06:00"}
seq: 11
origin: "session-report"
kind: "fix"
components: ["script/hillclimb-reads", "script/reader-compaction", "script/review-loop-plan"]
evidence: ["session-report"]
watches: []
test: "tests/scripts/test_hillclimb_reader_exclusion.py::HillclimbReaderExclusionCase::test_check_excludes_readers_with_pre_until_attachment_and_keeps_in_window_subagents, tests/scripts/test_hillclimb_reader_exclusion.py::HillclimbReaderExclusionCase::test_check_excludes_own_reader_in_open_window_explicit_id_run"
queue: ["881", "883"]
---

## Change

`reader_compaction.is_excluded_new_subagent` identifies newly discovered subagent transcripts that belong to the current hillclimb run's own readers (by run id or recorded print id) or whose first conversation row is stamped after `until_epoch` (skipping leading parent `queued_command` attachments copied before the cutoff). `hillclimb_reads.py check` and `list --run` exclude those subagents while still collecting their named stored files and keeping legitimate in-window subagents. `review_loop_plan.reviewer_brief` and `context_block` drop dead phase lines after the per-phase reviewer removal.

## Evidence

Reproduced on synthetic transcripts (both pre-until `queued_command` attachment rows and open-window explicit-id reader dispatches) before the fix; verified with `test_hillclimb_reads.py`, `test_code_phase.py`, `test_review_core.py`, `test_review_driver.py`, and `test_run_transcripts.py`.

## Result

`hillclimb_reads.py check` reaches exit 0 after reader subagents finish instead of looping on its own reader transcripts, and `reviewer_brief` carries no dead phase-scope branches.

## Watch

-

## Back-out

Revert the changes in `reader_compaction.py`, `read_run_store.py`, `page_print.py`, `run_rendering.py`, `hillclimb_reads.py`, `review_loop_plan.py`, and `test_hillclimb_reader_exclusion.py`.
