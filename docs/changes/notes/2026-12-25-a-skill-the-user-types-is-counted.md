---
type: "Change"
change_type: "fixed"
title: "A skill the user types is counted"
description: "The skill usage log gets a row for a skill the user types, not only for one the model starts."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T01:35:36-06:00"}
seq: 5
origin: "session-report"
kind: "fix"
components: ["script/log-skill-usage"]
evidence: ["census"]
watches: []
test: ""
---

## Change

`scripts/telemetry/log_skill_usage.py` also takes a prompt that starts with `/name` and then a space or the end. It looked only for a `<command-name>` tag. The Claude Code hook reference says the hook gets the line as the user typed it. A path such as `/tmp/x.md` gives no row.

## Evidence

census: the usage log holds 1 row of a typed skill for December against 830 of skills the model started, while the prompt history shows typed skills many times. Use counts back the choice of what to cut.

## Result

Nine prompt shapes tried by hand gave the right name or no row. No live session has written a row yet. Counts of typed skills before this change are too low.

## Watch

-

## Back-out

Revert the commit.
