---
type: "Change"
change_type: "removed"
title: "Two lines about deleted scripts are gone"
description: "The main session was told about peers named 'child of <name>', and the coder about a reading list. The scripts that made both were deleted on 2026-12-22."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-27T19:05:00-06:00"}
seq: 5
origin: "session-report"
kind: "fix"
components: ["rule/orchestration", "skill/coder-core"]
evidence: ["code read"]
watches: []
---

## Change

- `orchestration.md`: the line on a peer named `child of <name>` is deleted.
- `coder-core/SKILL.md`: "With a reading list, follow it and its rules" is deleted. The rest of the paragraph stays.

## Evidence

`review_loop_script.py` started the sessions with that title and `coder_packet.py` wrote the reading list. Both are deleted. A search of the skills, agents and scripts finds nothing that still makes either; `run_transcripts.py` reads the title from old transcripts only.

## Result

39 fewer words. No behavior should change. Not measured.

## Watch

Nothing.

## Back-out

Revert the commit.
