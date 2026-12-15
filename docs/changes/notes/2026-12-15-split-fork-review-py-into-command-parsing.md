---
type: "Change"
change_type: "changed"
title: "Split fork_review.py into command parsing, transcript reading, and review-gap verification"
description: "Split claude/.claude/scripts/lib/fork_review.py (836 lines) into fork_review_commands.py (212 lines), fork_review_transcript.py (417 lines), and fork_review.py (268 lines) with no behavior changes."
generated: {"by": "antigravity/gemini-4", "at": "2026-12-15T07:25:24-06:00"}
seq: 1
origin: "work-count"
kind: "fix"
components: ["script/fork-review"]
evidence: ["tests"]
watches: []
test: ""
queue: "707"
---

## Change

Split `claude/.claude/scripts/lib/fork_review.py` (previously 836 lines, over the 800-line limit) along its three natural responsibility boundaries:

- `claude/.claude/scripts/lib/fork_review_commands.py` (212 lines): bash command and stop-file parsing (`starts_review`, `placed_script_calls`, `targeted_check`, `is_incomplete_stop_write`, `TargetedCheck`).
- `claude/.claude/scripts/lib/fork_review_transcript.py` (417 lines): single-pass code-fork transcript segment reader (`ForkReader`, `read_fork_review`, `Segment`, `Tick`, `ForkReview`) and transcript-only segment predicates (`segment_reviewed`, `loop_finished`, `driver_reviewed`, `phase_ticks`, `last_phase_check`).
- `claude/.claude/scripts/lib/fork_review.py` (268 lines): review-gap and targeted-receipt verification, hook entry points (`missing_review_reason`, `read_hook_fork`, `transcript_path_of`), and public compatibility exports (`REASON`, `HOOK_FORK_READS`, `starts_review`, `REVIEW_RUNS_LINE`).

Updated `tests/scripts/toolkit_paths.py` (`CODER_GATE_LIB_MODULES`) and `claude/.claude/scripts/CLAUDE.md` owner lines to include the two new sibling modules.

## Evidence

`bash tests/lint.sh` passes cleanly on all changed files, targeted tests (199 tests in 6 files) pass, and full `bash tests/run.sh` (5,089 tests in 254 files) passes with 0 failures.

## Result

All three `fork_review*` modules sit well under the 800-line limit while preserving every caller and test contract unchanged.

## Watch

-

## Back-out

Revert the commit to restore the single `claude/.claude/scripts/lib/fork_review.py` file.
