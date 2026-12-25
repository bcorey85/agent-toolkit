---
type: "Change"
change_type: "fixed"
title: "A wait for a resumed agent never returns its old report"
description: "code_wait.py agent returned the report from before a resume as the answer to it when no earlier wait had printed that report; it now waits for a report newer than the last message to the agent."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T04:10:04-06:00"}
seq: 2
origin: "session-report"
kind: "fix"
components: ["script/code-wait"]
evidence: ["session report", "tests", "replay on real transcripts"]
watches: []
---

## Change

- `code_wait.py agent`: a report, handed back or plain text, older than the last message the agent got from its caller or a peer is not printed. The wait says `Still working` until a newer one comes.
- `loop_transcript.py`: a read also knows the line of the last such message.

## Evidence

A session resumed an agent and got the earlier report back at once, as if it answered the message. The wait only skipped a report that an earlier wait had printed. Agents now run in the foreground, so their first report is never printed by a wait.

## Result

One new test fails without the change and passes with it. Of 34,342 saved agent transcripts with a hand-back, 19 end with a message newer than the last hand-back. 12 of these ended with a plain text and no second hand-back: a wait on such an agent keeps saying `Still working`, where it gave the old report before. None of the 11 finished agents without a hand-back that got a message is held up.

## Watch

Nothing.

## Back-out

Revert the commit.
