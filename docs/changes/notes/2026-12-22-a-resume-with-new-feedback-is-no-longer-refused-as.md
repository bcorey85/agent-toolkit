---
type: "Change"
change_type: "fixed"
title: "A resume with new feedback is no longer refused as a repeat stop"
description: "phase_start.py --resume counts its own note in the repeat-stop check and records it in resume.json."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-22T07:57:38-06:00"}
seq: 1
origin: "session-report"
kind: "fix"
components: ["script/phase-start"]
evidence: ["reproduced in a scratch repo"]
watches: []
test: "tests/scripts/test_phase_start_notes.py::PhaseStartNotesTest.test_resume_after_a_repeat_stop_goes_on_for_new_feedback_only"
asked: "2026-12-22: the user picked the /code resume bugs (#942, #944, #946, #947) to fix, from a list that described each one"
queue: "942"
---

## Change

The note is read once, before the repeat-stop check, and saved to run-notes.txt before the resume record is written. The record's feedback digest is that of the note this resume got.

## Evidence

After a `Repeat stop:` stop, a resume with a new note exited 3 and the note was lost: the check ran before the note was saved, and the resume record lagged one resume behind.

## Result

New feedback resumes the run. The same feedback with nothing changed still exits 3 with nothing written.

## Watch

-

## Back-out

Revert the commit.
