---
type: "Change"
change_type: "changed"
title: "Write lane scratch in code-phase"
description: "A lane puts scratch output in its worktree's run folder before research, leaving the plan folder for guarded cleanup."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-19T20:43:04-06:00"}
seq: 2
origin: "session-report"
kind: "procedure-rule"
components: ["shared/lane-brief"]
evidence: ["procedure run"]
watches: []
proof: ["2026-12-19: fix/close-801-802 resolved the linked worktree's code-phase path and wrote 801-research.log, 801-research.rc, 801-checks.txt and 801-adr-tests.log there. An isolated cleanup-close run removed the ordinary ignored plan (exit 0), refused foreign.txt and research.log in another (exit 2), and preserved all four scratch files and all refused files by checksum."]
queue: "801"
---

## Change

`claude/.claude/skills/_shared/lane-brief.md` gives the lane a destination before `/eng-spec` starts. Use fresh paths under the worktree's Git `code-phase` directory for run logs, research output and exit status, and the checks list. Report write failures instead of falling back to the task folder.

## Evidence

Two lanes left scratch output in their plan folders. The lane chooses where to redirect commands; the research runner names only the questions and research artifacts, and the capped suite example left the log destination open.

## Result

The linked worktree kept its run output outside the task folder. The isolated cleanup exercise succeeded on the first attempt for the ordinary plan and refused the foreign files without changing them. All 120 existing ADR flow tests passed. This changes neither cleanup nor ownership of any existing file.

## Watch

-

## Back-out

Revert the scratch destination in the lane brief and its anchor.
