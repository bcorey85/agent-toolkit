---
type: "Change"
change_type: "changed"
title: "Collapse adr_flow and add close-branch automated checks"
description: "Collapse adr_flow.py and test_adr_flow.py under the 800-line limit and add automated CLI checks for close-branch AC13, AC14, and AC3."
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

Collapsed `claude/.claude/skills/adr/scripts/adr_flow.py` from 907 to 740 lines by consolidating repo lookup, prep input resolution, slug/key derivation, ADR checks, and shared `script_utils` helpers with no behavior change. Collapsed `tests/scripts/test_adr_flow.py` from 1534 to 799 lines by sharing repo/CLI/assertion helpers and folding repetitive cases into subtests while preserving all behaviors and assertions. Added automated CLI checks in `tests/scripts/test_close_state.py` for close-branch AC13 (ADR default and plan yes/no) and AC14 (done refused before cleanup), and in `tests/scripts/test_git_discipline_publishing.py` for AC3 (quiet PR creation and push on unreviewed branches).

## Evidence

`python3 tests/parallel_tests.py test_adr_flow.py test_close_state.py test_git_discipline_publishing.py` (46 tests, 0 failed) and `bash tests/lint.sh` over all changed files passed.

## Result

`adr_flow.py` (740 lines) and `test_adr_flow.py` (799 lines) are both under the 800-line limit, and AC13, AC14, and AC3 now have automated CLI checks.

## Watch

-

## Back-out

Revert the commit on `collapse/adr-flow-close-checks`.
