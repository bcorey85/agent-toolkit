---
type: "Change"
change_type: "removed"
title: "Delete 18 dead helpers across script_core, script_state_io, script_text and phase_start"
description: "Delete 18 zero-caller functions and classes across script_core, script_state_io, script_text, script_utils and phase_start plus their dead unit tests."
generated: {"by": "antigravity/gemini-4-neon", "at": "2026-12-13T21:31:55-06:00"}
seq: 18
origin: "user"
kind: "fix"
components: ["script/script-utils", "skill/code"]
evidence: ["census"]
watches: []
test: ""
queue: "7"
---

## Change

Deleted 18 zero-caller symbols verified across `agent-toolkit`, `dotfiles`, and `agent-evals`: `check_record_base` and `base_relates_to_head` from `code/phase_start.py`; `restore_index_entries`, `matches_head`, and `commits_since` from `lib/script_core.py`; `tool_use_calls`, `frontmatter_line_number`, `sortable_unique_id`, `locations_named`, `read_collapsed_text`, `paths_named`, `names_a_file`, `_path_candidates`, `first_absolute_path`, `can_append`, and `next_numbered_dir` (plus unused imports/regexes) from `lib/script_state_io.py`; `ItemNumberError`, `numbered_items`, and `drop_numbered` from `lib/script_text.py`; their re-exports in `lib/script_utils.py`; and their dead unit tests in `tests/scripts/test_script_utils.py`.

## Evidence

census

## Result

Net -456 lines of dead code and dead tests removed with zero behavior changes.

## Watch

-

## Back-out

Revert the commit.
