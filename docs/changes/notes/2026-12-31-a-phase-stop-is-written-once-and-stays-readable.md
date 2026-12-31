---
type: "Change"
change_type: "changed"
title: "A phase stop is written once and stays readable"
description: "The full stop goes to stop.md in the breakdown page's form; the reply holds the result, each ask and check, and the next step. Each stop that passes its check is kept in the run folder."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-31T13:35:00-06:00"}
seq: 4
origin: "user"
kind: "user-rule"
components: ["skill/code", "shared/walk", "skill/close-branch", "script/waiting-stops"]
evidence: ["user rule", "procedure run"]
watches: []
proof: ["a session wrote stop.md and the reply of a saved phase from this text, 2026-12-31: reply 220 words, file 990"]
asked: "2026-12-31: a stop is written once, no ask or failure stands only in the file, earlier stops stay readable, and code/SKILL.md loses words by it"
unmeasured: "Whether the user reads a stop faster. The reply has been written once from this text, on a saved phase."
searched: {"by": "rg over the skills, agents, scripts, tests and README for the labels of the old stop and for stop.md", "others": ["skills/close-branch/SKILL.md joined: it reads Still uncertain and Not yet as heads, no longer as labels", "skills/_shared/walk.md joined: only a close's message has a walk row", "skills/code/page-look.md joined: a row left alone is an ask"]}
queue: "1151"
---

## Change

- **`stop.md`** is the full text: heads, short headlines, labelled fragments, no table.
- **The reply** has the phase and its risk, the result in one sentence, one line for each ask, failure and human check, the next step with the commit subject, and the key that opens the full text. New here, Plan changed, Left as two, Read first, Not yet, Size and Still uncertain stand in the file alone.
- **`waiting-stops --check`** copies a stop that it accepts to `<run folder>/stops/<date and time>-<phase>.md`. The same text a second time, or with only its mark turned to `no`, adds nothing. Nothing deletes the folder before the worktree goes.

Files: `claude/.claude/skills/_shared/walk.md`, `claude/.claude/skills/code/SKILL.md`.

## Evidence

The user, 2026-12-31: every stop was written twice.

## Result

The stop of a saved phase, written again by its own session: reply 220 words, 267 before; file 990 words, 1,034 before. `code/SKILL.md` has 2,975 words, 3,230 before.

## Watch

The first stops the user answers: is something asked back that stood only in the file?

## Back-out

Revert the commit.
