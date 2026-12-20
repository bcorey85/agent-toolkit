---
type: "Change"
change_type: "changed"
title: "A lane whose orchestrating session ended asks the user to re-point it"
description: "The lane brief tells a lane whose orchestrating session ended to ask the user in its own pane for a live session and run the printed lanes.py set-orchestrator line."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-19T17:37:38-06:00"}
seq: 6
origin: "session-report"
kind: "procedure-rule"
components: ["skill/lane-brief"]
evidence: ["procedure run"]
watches: []
proof: ["2026-12-19: scratch lane demo-lane with an orchestrator id no live session holds; phase_start.py --new-run exited 1 saying the orchestrating session has ended, marking this lane's own session and printing `lanes.py set-orchestrator demo-lane <session name or id>`; running that line with a live session id printed changed true, and the next phase_start.py --new-run exited 0 with the base sha."]
queue: "812"
---

## Change

In `claude/.claude/skills/_shared/lane-brief.md` § Report only to the orchestrating session, one bullet: when `phase_start.py` says the orchestrating session has ended, ask the user in your own pane to pick a live session other than this lane, run the printed `lanes.py set-orchestrator` line, and report to that session from then on; when it says no other live session exists, ask the user to start or resume the orchestrating session and follow the next step it prints.

## Evidence

procedure run

## Result

A lane that outlived its orchestrating session has one channel to the user and one command to re-point itself; the run above shows the refusal, the re-point and the next start going on.

## Watch

-

## Back-out

Remove the line; a lane whose orchestrator ended is stuck again.
