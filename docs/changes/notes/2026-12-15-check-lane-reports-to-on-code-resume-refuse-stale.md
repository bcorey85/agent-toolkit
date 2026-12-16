---
type: "Change"
change_type: "fixed"
title: "Check lane reports_to on /code resume, refuse stale stop.md in code_relay, and verify applied findings"
description: "Check lane reports_to on /code resume, refuse stale stop.md files older than phase-start markers in code_relay.py, and verify applied findings against git diff (or untracked files) before reporting them."
generated: {"by": "antigravity/gemini-4-neon", "at": "2026-12-15T23:39:29-06:00"}
seq: 9
origin: "work-count"
asked: "2026-12-16: the user told the orchestrating session to merge every non-bench queue item, these fixes included, for the morning toolkit release."
kind: "fix"
components: ["script/phase-start", "script/code-relay", "skill/code"]
evidence: ["tests"]
watches: []
test: "tests/scripts/test_code_relay.py::RelayTest.test_a_waiting_stop_older_than_phase_start_exits_1_and_does_not_relay"
queue: "85"
---

## Change

- Updated `claude/.claude/scripts/code/phase_start.py` to check `report_to_refusal(repo)` on `--resume` as well as `--new-run`, exiting non-zero with live session names before touching the run folder when the lane's `reports_to` session is not live.
- Updated `claude/.claude/scripts/code/code_relay.py` with `stop_older_than_phase_start(folder, stop)` so any unbounced `stop.md` (waiting or finished) older than `phase-base`, `resume.json`, or `phase.json` exits 1 with `NO_STOP_RULE` without writing `relayed`.
- Updated `claude/.claude/skills/code/SKILL.md` Step 4e bullets 3 and 5 so applied (`fixed`) findings reported in a stop are checked against `git diff <base> -- <file>` (or by reading the file if untracked) and marked `landed` or `not landed`.

## Evidence

Before the change, `test_a_resume_whose_report_to_session_is_not_live_stops_and_lists_the_live_names` failed (`0 == 0`) and `test_a_waiting_stop_older_than_phase_start_exits_1_and_does_not_relay` failed (`0 != 1` for both waiting and finished stale stops in `code_relay.py`). After the change, both tests pass.

## Result

Resumed `/code` runs refuse dead `reports_to` lane targets before mutating state, `code_relay.py` never relays a stale pre-phase-start `stop.md` (waiting or finished), and Step 4e verifies applied findings against the live diff or untracked file.

## Watch

-

## Back-out

Revert the edits to `phase_start.py`, `code_relay.py`, `skills/code/SKILL.md`, `tests/scripts/test_phase_start.py`, and `tests/scripts/test_code_relay.py`.
