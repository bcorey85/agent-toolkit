---
type: "Change"
change_type: "fixed"
title: "Stale run notes from an earlier run no longer reach coders"
description: "Run notes belong to one run: notes left by an earlier run are set aside, never injected."
generated: {"by": "claude-code/claude-sonnet-5-5", "at": "2026-12-15T11:02:18-06:00"}
seq: 4
origin: "bench"
kind: "fix"
components: ["script/phase-start", "script/coder-packet"]
evidence: ["bench"]
watches: []
test: "tests/scripts/test_coder_packet.py::CoderPacketTest.test_a_resume_with_no_start_record_does_not_carry_an_earlier_runs_notes_into_the_packet"
---

## Change

Notes from an earlier run reached coders as binding run notes after a resume with no start record (removal smoke 3, #157): phase_start.py appended new feedback to the stale run-notes.txt and coder_packet.py injected the lot. Now each run has a run id in start.json, phase_start.py stamps run-notes.txt with it in run-notes.id, notes not stamped with the current run's id are moved to run-notes.prev.txt on any start, and coder_packet.py and code_phase.py read the notes only through run_notes_owner.owned_notes_path.

A run already in flight with unstamped notes has them set aside at its next phase_start and must re-add them.

## Evidence

A run folder held run-notes.txt and a stamp from an earlier run; a resume with no start record carried the old text into the packet.

## Result

The packet carries only the current run's notes; the earlier text sits in run-notes.prev.txt.

## Watch

Whether a legacy in-flight run loses notes it still needed.

## Back-out

Revert the change; readers go back to reading run-notes.txt unchecked.
