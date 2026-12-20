---
type: "Change"
change_type: "changed"
title: "Separate the phase base from run identity and share launch ordering"
description: "Phase start selects its snapshot independently of note ownership and uses one ordering rule for typed and Skill launches."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-19T17:13:26-06:00"}
seq: 4
origin: "user"
asked: "2026-12-19: The user selected separating phase snapshots from run identity and sharing launch ordering while retaining the three eligibility policies."
kind: "fix"
components: ["skill/code", "script/phase-start"]
evidence: ["user"]
watches: []
test: "tests/scripts/test_phase_start_notes.py::PhaseStartNotesTest.test_resume_across_two_phases_keeps_run_notes_for_coder_packet"
queue: "818"
---

## Change

`phase_start.py` decides which run can supply the id before selecting the phase snapshot. Fresh snapshots and legacy backfills use one write path. `code_launch_notes.py` compares the first eligible typed and Skill launches by transcript position, with Skill first on ties.

## Evidence

The audit found separate decisions about keeping the start record, inheriting notes and choosing the phase base. Three readers also compared launch positions independently.

## Result

Eight CLI calls matched before and after. A committed tick moved the base and kept both notes. Switching plans at that same HEAD moved the old notes aside. A newer foreign launch still blocked note import, while backfilling a legacy record preserved its launch stamp.

## Watch

-

## Back-out

Revert both selectors and their owner line together.
