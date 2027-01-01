---
type: "Change"
change_type: "changed"
title: "Hook blocks go in the run notes at a phase stop or a close"
description: "A hook block no longer stands on a stop page or a close page. It goes in the run notes there, and in the report everywhere else."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2027-01-01T09:18:18-06:00"}
seq: 2
origin: "user"
kind: "user-rule"
components: ["skill/code", "skill/close-branch"]
evidence: ["user rule"]
watches: []
proof: ["one run on a saved phase of a real ticket, 2027-01-01, with the stop page rule as it stood then, hook blocks and tool trouble go to run-notes.txt: the one point that the old page had under that head moved to the run notes, and page and reply left it out. It was tool trouble; no hook block came up in that run"]
asked: "2027-01-01: hook blocks go off the stop page; later that day the exact sentence in CLAUDE.md was approved"
unmeasured: "The rule loads every turn, but the meter cannot play a whole phase with a hook block up to its stop, so no on and off runs were made."
searched: {"by": "a fresh agent read CLAUDE.md, display.md, orchestration.md, agents, skills, scripts and the gate messages for where a block is reported", "others": ["skills/code/SKILL.md joined: its own words on hook blocks go, CLAUDE.md is the one home", "skills/_shared/reviewer/core.md stays: a reviewer puts a step that a block left undone on its first line, which is about unread code, not about listing blocks", "skills/_shared/lane-brief.md stays: a lane follows the same rule in CLAUDE.md"]}
queue: "1156"
---

## Change

`claude/.claude/CLAUDE.md` § Safety Rails: every block is listed in the report; at a `/code` stop or a close it goes in `run-notes.txt` instead. `claude/.claude/skills/code/SKILL.md` no longer says it a second time.

## Evidence

The user's ruling, 2027-01-01.

## Result

One saved phase, run before this change with the same order in the stop page rule: its tool trouble moved from the page to the run notes. No run had a hook block in it, and none was made with the sentence in CLAUDE.md.

## Watch

Does a session that was blocked in a phase write it in its run notes?

## Back-out

Revert the commit: the page rule and CLAUDE.md then disagree again.
