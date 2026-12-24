---
type: "Change"
change_type: "removed"
title: "The hook that blocked a repeated check is gone"
description: "quality-check-cap no longer blocks a test, lint or build run that repeats with no edit between; nothing replaces it."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T01:13:46-06:00"}
seq: 2
origin: "user"
kind: "user-rule"
components: ["script/quality-check-cap"]
evidence: ["user rule"]
watches: []
asked: "2026-12-23T23:46:09-06:00: the user ruled that the quality-check-cap hook is cut with no replacement, and that the work intake watches repeated check runs"
queue: "1058"
---

## Change

- `gates/quality_check_cap.py`, `lib/check_tree_state.py` and their two test files are deleted, with the hook's four entries in `settings.json`.
- Helpers that only the hook called are deleted, each after a search found no other caller outside tests: `stopped_on_missing_path`, `shell_parse_error_line` and `failed_without_a_result` (`lib/check_output.py`), `jq_field` and `EMPTY_INPUT` (`lib/hook_input.py`), `names_cargo_test_target` (`lib/check_scope.py`), `without_crate_wide_flags` and its cargo flag sets (`lib/check_runners.py`), `runs_only_after_success` and `step_surely_ran` (`lib/bash_ast_steps.py`). Tests whose only subject was one of them went too.
- `claude-doctor.sh` no longer expects the hook, `bash_ast_bench.py` no longer probes it, and `scripts/CLAUDE.md` no longer lists the deleted helpers.
- No skill, agent or rule text named the hook, so none changed. The advice in `coder-core` to send a run's output to a log file stays.

## Evidence

User ruling, 2026-12-23, on issue #1058. Two readers judged 40 of the 242 blocks the home machine logged in 21 days, blind to each other. Each called 20 of them wrong, 18 the same ones. They called 1 and 4 right. 14 and 15 came after a run whose output had been cut.

## Result

A repeated check runs. Limits: the sample is from the home machine only; the share of wrong blocks at work is not known.

## Watch

No watch id yet. The reading of repeated check runs with no change between them is in agent-evals, and its row in `edit-watches.json` is dated the day this cut goes live at work. A clear rise brings back a reminder that points to the saved log and never blocks.

## Back-out

Revert the commits of this change newest first, so the script is back before its settings entries: an entry whose script is missing blocks every shell command.
