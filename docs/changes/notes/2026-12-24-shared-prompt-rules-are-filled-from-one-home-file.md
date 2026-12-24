---
type: "Change"
change_type: "changed"
title: "Shared prompt rules are filled from one home file"
description: "A rule that several prompts share is written in one home file, and build_prompts.py fills it into every prompt that marks it."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T00:27:17-06:00"}
seq: 1
origin: "user"
kind: "fix"
components: ["agent/coder", "agent/smell-reviewer"]
evidence: ["tests"]
watches: []
test: "tests/scripts/test_build_prompts.py::CheckTest.test_check_refuses_a_prompt_out_of_date_with_its_shared_rule"
queue: "1052"
---

## Change

- `claude/.claude/scripts/tools/build_prompts.py`, renamed from `claude/.claude/scripts/tools/build_reviewers.py`: it fills every marker pair in the prompts under `agents/`, `skills/` and `rules/` from its home file, then builds the reviewers.
- `claude/.claude/skills/_shared/rules/copies.md`: the home of the definition of a copy. The text is the one the smell pack held, so no agent or pack changes.
- `tests/scripts/test_build_prompts.py`, renamed from `tests/scripts/test_build_reviewers.py`: the fixture copies every scanned folder, and a second test changes the shared rule and expects both prompts to be named.
- `tests/changed_scope.py`, `README.md`, `claude/.claude/skills/_shared/reviewer-calibration.md` and `docs/rule-anchors.md` name the new script.

## Evidence

The renamed test runs `--check` on the shipped tree.

## Result

By hand, on a scratch copy of `claude/.claude`, each edit made alone. `--check` exited 1 and named the file for each:

- a word changed in `copies.md` (named `agents/coder.md`, `packs/smell.md` and `agents/smell-reviewer.md`)
- one closing marker deleted
- a pair inside another pair
- the copies pair twice in `coder.md`
- a marker pair with no home file
- a home file that no prompt marks
- a marker inside `copies.md`

The build also exited 1 and wrote nothing for all but the first. After the word change, the build wrote three files, both prompts held the new word and `--check` exited 0. A new home file and marker pair were filled with no code change, a backslash included.

A prompt that loses its marker pair while another prompt keeps it now passes `--check`.

## Watch

-

## Back-out

Revert this change.
