---
type: "Change"
change_type: "removed"
title: "The helpers the scripted review path left behind are deleted"
description: "Helpers whose last caller was the deleted scripted review path are gone, with the landing check that looked for a review only that path started."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T20:08:37-06:00"}
seq: 10
origin: "user"
kind: "user-rule"
components: ["script/land-lane", "script/merge-gate", "script/code-wait", "script/verifier-rows", "script/escape-findings"]
evidence: ["user rule", "caller scan"]
watches: []
asked: "2026-12-22T19:37:44-06:00: the user said yes to removing the merge check that looks for a review the deleted scripts started"
unmeasured: "Dead code: no caller ran it, so no run changes"
queue: "971"
---

## Change

Deleted, with no caller outside tests:

- `land_lane.stop_on_active_review`, its calls in `land_lane.py` and `merge_gate.py`, `code_wait.running_review_pid` and the pid file name. Nothing writes that pid file since #395.
- `lib/named_test_targets.py`: `named_targets`, `missing_targets`, `target_is_missing` and `definition_pattern`. `named_test_targets` and `NODE_SEPARATOR` stay; three modules read them.
- `lib/verifier_rows.py`: the verifier prompt, its run rules and output folder, the smoke-test checklist and the diff hotspots.
- `lib/finding_paths.py`: `names_path` and the `texts_name_*` chain. `path_in_repo`, `path_has_tail` and `matching_repo_path` stay.
- `lib/source_text.py`: `normalized_block`, `has_tuple_syntax` and their helpers.
- `lib/process_group.py`: `stop_group`, `group_id` and the three result words. `STOP_WAIT_SECONDS` stays; `close_commands.py` reads it.
- `lib/review_row_vocab.py`: `validate_routes` and `LANES`. `check-labels` still applies the route and nit rules.
- `code/coder_report.py`: `already_applied_findings` and `finding_marker_lines`.
- Plan modules: `cited_phases`, `phase_line_range`, `test_strategy_range`, `test_strategy_section`, `gate_env_text`, `QUESTIONS_FILE_NAME`, `SAME_AS_PHASE`; `plan_impact.JSON_SCHEMA`; `standing_rulings.impact_rewords_criterion`.
- `tests/scripts/no_code_notes.py`, which nothing imports.
- `lib/verifier_rows.py`: the `CriteriaInputs` fields `mode`, `criteria_path`, `ticket_lines` and `manual_count`, `ISSUE_MODE`, and `partition_manual_items` with its moved-phase counts. `manual_items` now returns nothing: it stays for the errors it raises on a plan that does not parse.
- `lib/plan_criteria.py`: `run_criteria_entries`, folded into `labelled_ticket_criteria`.
- Plan modules: `ruling_deviation`, `is_ruling_by`, `USER_RULING`, `SESSION_RULING`, `PLAN_CHECK_OWNER_COMMAND`, `DEVIATION_RULING_PREFIX` and `SESSION_RULING_OWNER`.
- Constants: `review_row_vocab.RESULT_PASS_WITH_WARNINGS` and `RESULT_NOT_DISPATCHED`, `loop_end.RULED_BY_SESSION`, `ask_outcome_words.ACCEPTED`.
- The `scripts/code` entry `land_lane.py` put on `sys.path`.

Two /reflect findings from #395 are fixed here:

- `536a235863eef42c`: `validate_one_finding` in `lib/escape_findings.py` raises `EscapeFindingsError` with the index and the field for its own checks, so the message names the field once. `field_of` now serves the messages of `review_row_vocab` and `plan_impact`, and names no field for the latter.
- `1ce9caaab3a1ffca`: six test names in `test_full_check_receipt.py` said "review driver"; they now say whether the reader passes `accepts_skipped`. No assertion changed.

Left for later, because an open branch edits the files: `check_run_ids`, `review_test_evidence`, `latest_targeted_evidence`, `targeted_tested_tree`, `run_tested_tree`, `rows_of_run_since` and `receipt_problem` in `lib/full_check_receipt.py`; `targeted_setup_failed`, `targeted_no_result` and `_runs_targeted_check` in `review/full_check_targeted.py`.

Tests deleted, because their only subject is deleted code:

- `test_named_test_targets.py`: every case but the one on which words are targets, which now calls `named_test_targets`.
- `test_land_lane.py` and `test_merge_gate.py`: the stop during a review, one case each.
- `test_verifier_rows_inputs.py`: `VerifierPromptTest` and `ChecklistTest`. Its two cases on a moved line that stops the input read stay, now in `ResolveInputsTest`.
- `test_script_utils.py`: `NamesPathTest`, `NamesPathSigilTest`, `TextsNamePathTest`, and five cases of `TextsNamePathBySuffixTest`; its `path_has_tail` case stays.
- `test_source_text.py`: `NormalizedBlockCommasTest`.
- `test_process_group.py`: three `stop_group` cases, and the `group_id` assertion of one case.
- `test_plan_format.py`: three test strategy cases, two `gate_env_text` cases, and one each for `phase_line_range`, `cited_phases` and `impact_rewords_criterion`; the two `ruling_deviation` cases and the unread `RULING_ENTRY` and `SIGNOFF_PLAN` fixtures.

## Evidence

A scan of every top-level name in the scripts, before and after #395, listed the names that lost their last caller. `rg` over the toolkit, `~/dotfiles` and `~/agent-evals/bin` found no other caller.

## Result

Landing no longer reads `<git dir>/code-phase/pid`. A bad escape findings file prints `findings[0].file: must be a non-empty string`; before, it printed the field twice.

## Watch

-

## Back-out

Revert this branch's merge.
