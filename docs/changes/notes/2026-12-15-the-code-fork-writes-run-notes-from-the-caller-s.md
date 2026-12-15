---
type: "Change"
change_type: "fixed"
title: "The /code fork writes run notes from the caller's own launch bytes"
description: "The /code fork writes run notes with phase_start.py --note-from-launch, from the caller's own bytes, not text the fork retyped."
generated: {"by": "claude-code/claude-sonnet-5-5", "at": "2026-12-15T10:00:52-06:00"}
seq: 3
origin: "bench"
kind: "fix"
components: ["script/phase-start", "skill/code"]
evidence: ["bench"]
watches: []
test: "tests/scripts/test_phase_start.py::PhaseStartTest.test_note_from_launch_writes_the_callers_bytes_after_the_plan_and_phase"
---

## Change

phase_start.py gains --note-from-launch (exclusive with --note and --note-stdin), which reads the notes span of the calling session's newest /code launch (lib/code_launch_notes.py) and writes it with the same semantics as --note: a new run writes, a resume appends. The /code skill's run-notes rule and step 3 use it, so the fork never retypes a note.

The calling session is identified by CLAUDE_CODE_SESSION_ID in the fork's Bash env: the fork is a subagent in the same process, so the id is the calling interactive session's, and that session's transcript already holds the Skill tool_use args (or the typed command args) before the fork runs. The newest launch of the two kinds wins by position. The span drops leading + words, the resume word, the first operand and a phase number after a plan path; the rest is byte-exact.

It fails closed: with no session id, no transcript, no launch, or a launch for another repo (first absolute operand, else the record's cwd, must be inside the repo) it exits non-zero before any write.

## Evidence

A caller passed Skill args with a double space and curly quotes; the fork retyped them into --note and collapsed the space and straightened the quotes.

## Result

run-notes.txt is byte-equal to the caller's notes span.

## Watch

Whether a /code launch still writes a retyped note.

## Back-out

Revert the change; the fork goes back to passing notes through --note.
