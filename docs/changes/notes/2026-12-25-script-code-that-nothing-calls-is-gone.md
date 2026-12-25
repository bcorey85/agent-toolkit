---
type: "Change"
change_type: "removed"
title: "Script code that nothing calls is gone"
description: "About 2,800 lines of script code that no script, hook, skill or agent calls are gone, with the tests that tested only them. Nothing that runs changes."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T07:11:29-06:00"}
seq: 7
origin: "session-report"
kind: "fix"
components: ["script/ci-run", "script/capture-packets"]
evidence: ["caller count", "tests"]
watches: []
test: ""
---

## Change

- Eight whole files: `code/coder_report.py`, `tools/capture_packets.py`, `lib/human_turn_lookup.py`, `lib/git_alias_commits.py`, `lib/uncommitted_change.py`, `lib/redact_text.py`, `lib/age_text.py`, `lib/ask_outcome_words.py`.
- Parts of 47 other files, most of them in `ci_run.py`, `protected_lines.py`, `code_text.py`, `suites_on_github.py`, `branch_ci.py` and `command_runs.py`, with the imports, constants and private helpers only they used.
- The tests whose only subject was one of these parts.
- `scripts/CLAUDE.md` and the module headers no longer name them.

## Evidence

A count of every top-level name in the scripts against the scripts, skills, agents, shell files, settings, agent-evals and dotfiles. A name in a comment, a doc or a test is no caller. Most of it lost its last caller before or with 2.0.0. No work-log count was made: a function that nothing calls has no use to count.

## Result

No code asks for a removed name, lint passes and all script tests pass. A second count on the merged branch finds nothing new without a caller.

Left in place, each without a caller outside tests:

- `resume_review_gate.py` and the receipt writers of `full_check_receipt.py`: tests of hooks that still run need them.
- `bash_ast_steps.last_stage`, `check_scan.and_step_scopes`, `file_backup.restore_missing`, `read_run_store.is_printed`, `script_core.index_entry`, `git_calls.has_conditional_cd`, `git_calls.has_unfollowed_directory_move`, `source_paths.names_spec_file`, `hillclimb_reads.build_reads_parser`: tests of live code use them.
- `pipe_shell_check.py`: the gate replay test runs it.

`tools/capture_packets.py` was started by hand to refresh the reports under `tests/scripts/fixtures/packets/`. They can no longer be refreshed that way.

## Watch

Nothing.

## Back-out

Revert this change.
