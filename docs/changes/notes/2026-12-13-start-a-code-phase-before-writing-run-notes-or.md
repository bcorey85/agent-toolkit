---
type: "Change"
change_type: "fixed"
title: "Start a code phase before writing run notes or stopping early"
description: "Start the phase before notes or an early stop, save its base and stop if old instructions could be reused."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-13T23:29:17-06:00"}
seq: 20
origin: "session-report"
kind: "fix"
components: ["script/phase-start", "script/coder-packet", "skill/code"]
evidence: ["reproduction"]
watches: []
asked: "2026-12-15T17:02:00-06:00: The user ruled that PR 15 may land over the HOLD findings 2026-12-14-deterministic-run-notes-in-phase-start-py-and (script/phase-start, script/coder-packet) and 2026-12-15-a-ticket-scope-sibling-search-rule-in-the-coder (skill/code)."
test: "tests/scripts/test_phase_start.py::PhaseStartTest.test_fresh_run_refuses_to_dispatch_with_the_previous_runs_instructions"
---

## Change

`claude/.claude/scripts/code/phase_start.py` saves the selected base in the existing phase-base file and accepts `--note` or `--note-stdin` to write verified run notes verbatim on `--new-run` or append them verbatim on `--resume` (preserving exact whitespace and Unicode). It refuses a fresh run if old instructions remain after rotation, and a fresh start or resume if an old stop remains. `claude/.claude/scripts/code/coder_packet.py` automatically includes `<run folder>/run-notes.txt` verbatim at the top of the packet when present. In `claude/.claude/skills/code/SKILL.md` the phase starts once before notes, early stops and dispatch, using `phase_start.py` and `coder_packet.py` instead of manual notes copying.

When notes cannot move, restore the displaced stop before refusing the fresh start. `claude/.claude/scripts/lib/code_run_names.py` names the existing phase-base file for the writer and reader.

## Evidence

The old command exited successfully with the previous run's instructions still active when the rotation destination was a directory. A fresh note written before initialization also became a previous note. A fresh stop without initialization left older instructions in place on resume.

## Result

The failed move now returns nonzero without losing the notes. In a linked worktree a fresh start before an early hold left no older notes on resume; new notes plus appended feedback survived the next phase. This exercises the script order, not whether a native fork follows it or delivers the notes to each recipient. The standing comparison is pending.

Replayed the failed move with an active report. It disappeared from stop.md on the first prototype and was restored unchanged after the correction, in both ordinary and linked checkouts.

## Watch

Check the next interrupted run at the receiving coder, reviewer and fixer prompts, not only in the notes file. Look for a repeated start or a resume that read state too late.

## Back-out

Revert the phase-start and routing changes together. No new state format or migration.
