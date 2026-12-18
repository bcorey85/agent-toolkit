---
type: "Change"
change_type: "changed"
title: "Collapse adr_flow and add close-branch automated checks"
description: "Collapse adr_flow.py from 907 to 743 lines, keep all 119 original ADR regression tests plus one prep regression, and add automated CLI checks for close-branch AC13, AC14, and AC3."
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

Collapsed `claude/.claude/skills/adr/scripts/adr_flow.py` from 907 to 743 lines by consolidating repo lookup, prep input resolution, slug/key derivation, ADR checks, and shared `script_utils` helpers with no behavior change; `ticket_url` keeps the origin/master per-line match, so an empty `**URL:**` field stays empty even when the next line holds text. Restored `tests/scripts/test_adr_flow.py` to the origin/master suite (1534 lines, 119 tests, 308 assertion calls) and extracted only identical repeated setup into helpers (git add and commit, task dir plus draft, logging fake gh). One new prep CLI regression, `test_prep_empty_ticket_url_does_not_consume_next_line`, checks that text on the line after an empty `**URL:**` is not used as the ticket URL. The file is now 1525 lines with 120 tests and 310 assertion calls. An earlier 799-line version merged cases and lost test names, so it was rejected. Added automated CLI checks in `tests/scripts/test_close_state.py` for close-branch AC13 (ADR default and plan yes/no) and AC14 (done refused before cleanup), and in `tests/scripts/test_git_discipline_publishing.py` for AC3 (quiet PR creation and push on unreviewed branches).

## Evidence

`python3 tests/parallel_tests.py test_adr_flow.py test_close_state.py test_git_discipline_publishing.py` ran 144 tests (120 + 3 + 21), 0 failed, and `bash tests/lint.sh` over the three test files and `adr_flow.py` passed. The new regression failed before the `ticket_url` fix (the report printed `ticket url: notalink`) and passed after it.

Preservation: `python3 /tmp/nami-adr-compare.py` reports 119 unique tests in origin/master and 120 in the working file, 308 assertion calls in origin/master and 310 in the working file (the two extra belong to the one new test), 0 missing names, exactly one extra name (`test_prep_empty_ticket_url_does_not_consume_next_line`) and 0 functions with changed assertion ASTs. The `adr_flow.py` diff from `28696274` is only the origin/master per-line `ticket_url` loop (5 insertions, 2 deletions). Every test keeps a fresh HOME and git repository from `setUp`.

## Result

`adr_flow.py` is 743 lines (down from 907). `test_adr_flow.py` is 1525 lines (master 1534, a net cut of 9 including the new test), above the 800-line target: preserving every test and assertion took priority over size, and the remaining lines are test bodies, fixtures and assertions, not repeated setup. AC13, AC14, and AC3 keep their automated CLI checks.

## Watch

-

## Back-out

Revert the commit on `collapse/adr-flow-close-checks`.
