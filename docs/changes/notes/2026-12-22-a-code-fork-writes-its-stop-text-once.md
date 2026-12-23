---
type: "Change"
change_type: "changed"
title: "A code fork writes its stop text once"
description: "A /code, /review or /review findings= fork writes its stop to the stop file and replies with the file's path; the caller reads the file."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T20:34:57-06:00"}
seq: 13
origin: "hillclimb"
kind: "procedure-rule"
components: ["shared/fork-runner", "skill/review-run", "skill/review-findings", "skill/close-branch"]
evidence: ["transcript read"]
watches: []
proof: ["2026-12-22: a subagent ended a review-run from the new text in a throwaway repo; it wrote review-stop.md and its whole reply was `Stop written: <path>`"]
unmeasured: "No full /code or /close-branch run was made on the new text."
---

## Change

`_shared/fork-runner.md` ends a run on one line with the stop file's path, and that line says to read the file and say it unless the running skill says how to read it. `code_relay.py` already prints the stop file to the session. `/close-branch` Step 4, which does not use that script, now names the file it reads. A run that wrote no stop file still replies with the text.

Rule files: `claude/.claude/skills/_shared/fork-runner.md`, `claude/.claude/skills/review-run/SKILL.md`, `claude/.claude/skills/review-findings/SKILL.md`, `claude/.claude/skills/close-branch/SKILL.md`.

## Evidence

Seen in one user session of 2026-12-22, read by /hillclimb.

## Result

The stop text is generated once per run instead of twice.

## Watch

-

## Back-out

Revert this commit.
