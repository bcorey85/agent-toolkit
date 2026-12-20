---
type: "Change"
change_type: "fixed"
title: "Targeted checks omit deleted files from linters and per-file commands"
description: "Targeted checks filter deleted and missing files out of placeholder expansion and per-file targeted commands."
generated: {"by": "antigravity/gemini-neon", "at": "2026-12-19T17:14:11-06:00"}
seq: 4
origin: "work-count"
kind: "fix"
components: ["script/full-check"]
evidence: ["work 2026-12-17: targeted check failed on eslint 'No files matching' after a phase deleted a file"]
watches: []
test: "tests/scripts/test_targeted_review_check.py::TargetedReviewCheckTest.test_targeted_check_omits_deleted_and_moved_files_from_eslint_and_tests"
queue: "813"
---

## Change

Filter out non-existent files in `coder_gate_commands.py` (`scoped_file_names` and `fill_files`) so `{files:...}`, `{tests:...}`, and `{jest-tests:...}` placeholders only pass paths that exist on disk. In `full_check_targeted.py`, strip deleted-file arguments from per-file targeted commands and drop a command when all of its file targets were deleted.

## Evidence

When a phase moved or deleted a file named in the plan with plain `mv`, `plan_gate_commands` merged plan-named test paths into `covered_paths` and expanded `eslint {files:.ts}` with the deleted path, causing eslint to exit 2 with "No files matching the pattern".

## Result

Moving a targeted file with plain `mv` passes only the existing destination path to `eslint` and `vitest`; deleting all targeted files passes without invoking them.

## Watch

-

## Back-out

Revert the `coder_gate_commands.py`, `full_check_targeted.py`, and `test_targeted_review_check.py` changes.
