---
type: "Change"
change_type: "fixed"
title: "The stop writer accepts the run notes"
description: "write_stop.py writes run-notes.txt, which every /code run keeps, and no longer lists two files that nothing writes."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T12:59:03-06:00"}
seq: 20
origin: "session-report"
kind: "fix"
components: ["script/write-stop", "skill/code"]
evidence: ["real run"]
watches: []
test: ""
---

## Change

`write_stop.py` writes a file in the run folder when Write cannot. `/code` keeps `run-notes.txt` there, but the script refused that name. It now takes it. `close-review-notes.txt` and `verifier-report.json` leave its list: no skill, agent or script writes or reads them.

## Evidence

real run: a build on 2026-12-25 gave the script its run notes and got exit 2. It then read the old file and wrote the new one with Write, three calls in place of one.

## Result

The script's tests pass. No new test: the fault cost two calls and no wrong record.

## Watch

-

## Back-out

Revert the commit.
