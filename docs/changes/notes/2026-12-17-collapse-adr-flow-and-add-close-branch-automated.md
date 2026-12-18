---
type: "Change"
change_type: "changed"
title: "Collapse adr_flow and add close-branch automated checks"
description: "Collapse adr_flow.py from 907 to 740 lines, keep all 119 original ADR regression tests, and add automated CLI checks for close-branch AC13, AC14, and AC3."
generated: {"by": "antigravity/gemini-4", "at": "2026-12-17T22:06:45-06:00"}
seq: 2
origin: "session-report"
kind: "fix"
components: ["script/adr-flow", "script/close-state", "script/git-discipline-gate"]
evidence: ["tests/scripts/test_adr_flow.py", "tests/scripts/test_close_state.py", "tests/scripts/test_git_discipline_publishing.py"]
watches: []
test: "tests/scripts/test_close_state.py::CloseStateTest.test_done_refused_before_cleanup_for_adr_yes"
queue: ["786", "787", "785"]
---

## Change

Collapsed `claude/.claude/skills/adr/scripts/adr_flow.py` from 907 to 740 lines by consolidating repo lookup, prep input resolution, slug/key derivation, ADR checks, and shared `script_utils` helpers with no intended behavior change; the one known difference is `ticket_url` (adr_flow.py:150), which now matches across a line break, so an empty `**URL:**` field returns the first word of the next non-blank text, even when that text is on a later line; it is left as is because the criteria freeze the script. Restored `tests/scripts/test_adr_flow.py` to the origin/master suite (1534 lines, 119 tests, 308 assertion calls) and extracted only identical repeated setup into helpers (git add and commit, task dir plus draft, logging fake gh), which brings it to 1516 lines. An earlier 799-line version merged cases and lost test names, so it was rejected. Added automated CLI checks in `tests/scripts/test_close_state.py` for close-branch AC13 (ADR default and plan yes/no) and AC14 (done refused before cleanup), and in `tests/scripts/test_git_discipline_publishing.py` for AC3 (quiet PR creation and push on unreviewed branches).

## Evidence

`python3 tests/parallel_tests.py test_adr_flow.py test_close_state.py test_git_discipline_publishing.py` ran 143 tests (119 + 3 + 21), 0 failed, and `bash tests/lint.sh tests/scripts/test_adr_flow.py` passed.

Preservation: `python3 /tmp/nami-adr-compare.py` reports 119 unique tests in both origin/master and the working file, 308 assertion calls in both, 0 missing names, 0 extra names and 0 functions with changed assertion ASTs. `git diff --exit-code 28696274` over `adr_flow.py`, `test_close_state.py` and `test_git_discipline_publishing.py` is empty. Every test keeps a fresh HOME and git repository from `setUp`.

## Result

`adr_flow.py` stays at 740 lines (down from 907). `test_adr_flow.py` is 1516 lines (master 1534, a net cut of 18), above the 800-line target: preserving every test and assertion took priority over size, and the remaining lines are test bodies, fixtures and assertions, not repeated setup. AC13, AC14, and AC3 keep their automated CLI checks.

## Watch

-

## Back-out

Revert the commit on `collapse/adr-flow-close-checks`.
