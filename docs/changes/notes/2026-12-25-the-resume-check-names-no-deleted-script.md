---
type: "Change"
change_type: "fixed"
title: "The resume check names no deleted script"
description: "The two messages of the /code resume check no longer name phase_start.py, which is deleted."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T01:35:37-06:00"}
seq: 6
origin: "session-report"
kind: "fix"
components: ["script/resume-review-gate"]
evidence: ["real run"]
watches: []
test: ""
---

## Change

`scripts/code/resume_review_gate.py`: both messages speak of the resume of the run, and the one that asks for a phase check names the run folder's `phase-base` file. When the check blocks is unchanged.

## Evidence

real run: a search for the deleted script's name. No script writes a resume record now, so the messages show only in a run folder left by an older version.

## Result

Text only.

## Watch

-

## Back-out

Revert the commit.
