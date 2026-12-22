---
type: "Change"
change_type: "removed"
title: "The retired scripted review path is deleted"
description: "code_phase.py, review_driver.py, review_core.py, stray_guard.py, coder_packet.py and the eight modules only the scripts used are gone; /code, /review and /close-branch already ran the review loop from skill prose."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T17:30:00-06:00"}
seq: 8
origin: "user"
kind: "user-rule"
components: ["script/code-phase", "script/review-driver", "script/review-core", "script/stray-guard", "script/code-wait", "script/fork-children", "script/loop-credit", "script/coder-packet"]
evidence: ["user rule", "work logs"]
watches: []
test: ""
asked: "2026-12-22T17:30:00-06:00: the user said yes to deleting the old review scripts now, ending the two-week watch early"
unmeasured: "The work logs could not say whether the prose loop matches the scripts on escapes, asks or cost; they show no retired-script run at work after 2026-12-13"
queue: "395"
---

## Change

- Deleted: `code/code_phase.py`, `code/coder_packet.py`; `review/review_driver.py`, `review_core.py`, `review_core_cli.py`, `stray_guard.py`, `harness_call.py`, `review_loop_plan.py`, `review_rows.py`; `lib/change_removal.py`, `path_summary.py`, `ruled_change_text.py`, `signoff_lines.py`.
- Moved: the four loop-end reasons that earn credit into `review/loop_credit.py`; `validate_one_finding` into `lib/escape_findings.py`.
- Trimmed: the `review` verb of `code_wait.py`; the findings-count line of `code_relay.py` (only the driver wrote its input); the loop stop, `loop` key and `--repo` of `fork_children.py`; the driver and after-coder reading in `fork_review.py`, `fork_review_commands.py` and `fork_review_transcript.py`; and many helpers left with no caller. Some such helpers remain in `lib/verifier_rows.py`, `lib/finding_paths.py`, `lib/source_text.py`, `lib/full_check_receipt.py`, `lib/process_group.py`, `lib/review_row_vocab.py`, `code/coder_report.py`, `review/full_check_targeted.py` and the plan modules; they are left for a follow-up. Refusals in `merge_gate.py` and `round_cap_coverage.py` no longer name a retired script; no check changed.
- `code_wait.running_review_pid` stays because `land_lane.py` calls it, but no script writes its pid file now.

A session could, and now cannot:

- run a whole review headless with `review_driver.py`, on Claude Code, `agy` or Pi, or from another program;
- start or wait on that driver with `code_wait.py review`, or stop it with `fork_children.py`;
- run a phase's handoff through `code_phase.py start` and `after-coder`;
- print a phase's coder prompt with `coder_packet.py`;
- step the loop by hand with the `review_core.py` commands;
- have a script put back files a fix pass changed outside its scope. The prose loop reports those files and leaves them.
- hand back a /code run on the strength of a `review_driver.py` or `code_phase.py` call. It needs the prose loop's own ending.

What the two checks only the scripts ran caught:

- `signoff_lines.py` told a user's standing ruling from a session's, to label who settled a reword ask. The prose loop has no such label check; user rulings come from `phase_rulings.py list --by user`.
- `ruled_change_text.py` settled an accepted ask whose note said no code change, so no fixer ran on it. In the prose loop the session makes that ruling itself.

What `coder_packet.py` carried that neither the step 3 prompt in `skills/code/SKILL.md` nor the plan carries:

- The files outside its folder that a pattern file imports, found by reading its imports (relative paths, `tsconfig.json` and `package.json` aliases, Python relative imports), and the rest of any test helper folder among them, up to 15 files. The prompt names a sibling file and the test helpers it imports, but the code-fork picks them with `ls` and reads no source file, so an imported helper can be missed.
- Fixed rules for picking the sibling. The code-fork now judges it.
- Refusals: gate evidence that is the placeholder text, or is given for a phase with no gate or a closing phase; run notes stamped with another run's id. `phase_start.py` still moves such notes aside.

The plan ranges, cited phases, criteria file, domain language, existing and new files, run notes, gate evidence and reading rules are all in the prompt.

Tests moved onto the live functions:

- `test_loop_credit.py` (new), from `test_review_driver_credit.py`: clean end, HEAD-measured review, no passed check, three CI-deferred cases, branch exit with CI queued, the record command round trip, every finding skipped, every ask rejected (new), a check the setting skipped, seven round-cap cases.
- `test_review_credit.py`, from `test_review_driver_base.py`: six cases of the default base of a standalone review; the seventh (credit measured from the merge base) went, because another credit test covers it. `standalone_base` had no other test.
- `test_verifier_rows_inputs.py`, from `test_review_driver_pi.py`: the two ticket-label cases.
- `test_code_wait.py`: a check runs outside the caller's process tree, from the driver form of the same test.
- `test_fork_review_gate.py`: nine cases that used the driver as their finished review now use a tick; `test_coder_gate.py`: two use a stop write; two replay fixtures use a tick, with the same expected decisions.

- From `test_coder_packet.py`: `test_domain_language.py` (new) checks the terms and word rulings `domain_language.py` prints; `test_phase_start_notes.py` checks that a resume with no start record sets an earlier run's notes aside, and its two-phase case now stops at `run-notes.txt`; `test_spec_surfaces.py` checks a plan under a plain repo's `.git` folder.

Tests deleted, because their only subject is deleted code:

- Whole files: `test_change_removal.py`, `test_code_phase.py`, `test_coder_packet.py`, `test_path_summary.py`, `test_review_core.py`, `test_review_core_checks.py`, `test_review_core_reviewers.py`, `test_review_core_stray_guard.py`, `test_review_driver.py`, `test_review_driver_resume.py`, `test_ruled_change_text.py`, `test_signoff_lines.py`, `review_core_test_support.py`, `review_driver_test_support.py`. `test_review_driver.py` held three criteria tests that `test_verifier_rows_inputs.py` and `test_verifier_rows.py` already cover.
- From `test_review_driver_credit.py`: the agy label and the driver running the check. From `test_review_driver_base.py`: the `--base` flag. From `test_review_driver_pi.py`: the prose retry and the ruling with no reason.
- From `test_code_wait.py`: the driver exit, old result, second start and signal cases. From `test_code_relay.py` and `test_plan_edit.py`: one findings-count case each. From `test_fork_children.py`: the 20 loop-stop cases. From `test_plan_format.py`: the 14 `SignoffLinesTest` cases. From `test_worktree_snapshot.py`: the nine `working_tree_changes` cases. From `test_fork_review_gate.py`: three driver start and wait cases and five after-coder and code_phase cases.

## Evidence

The user ruled on 2026-12-22 to delete now. Work logs through 2026-12-19 show no run of the four scripts after 2026-12-13.

## Result

The hand-back and TaskStop decisions were run before and after on 3,351 code-fork transcripts on this machine. 62 hand-backs changed from allowed to sent back, and all 62 had passed because the driver ran. No other decision and no reason text changed.

## Watch

-

## Back-out

14716fdf is the last commit with the scripts. Revert this branch's merge, or read one file with `git show 14716fdf:claude/.claude/scripts/review/review_driver.py`.
