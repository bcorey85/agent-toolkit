---
type: "Change"
change_type: "fixed"
title: "A /code stop names its task"
description: "The stop file of /code names its task, and a new session takes nothing from another task's stop or run notes."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T00:12:43-06:00"}
seq: 3
origin: "session-report"
kind: "fix"
components: ["skill/code"]
evidence: ["real run"]
watches: []
test: ""
unmeasured: "No model run was made with the new line."
---

## Change

`skills/code/SKILL.md`: every `stop.md` carries a `Task:` line, the same as the first line of `run-notes.txt`. After a /clear or in a new session, a stop or run notes whose `Task:` line names another task is not part of the state. For an older stop without the line, its plan path or commit subject tells the task. The close already read only a stop of its own task; now it can tell.

## Evidence

real run: in a checkout where one issue was being built, the run folder still held the stop of an earlier issue, and the text told a new session to read it first. No wrong build was seen.

## Result

Not run.

## Watch

-

## Back-out

Revert the commit.
