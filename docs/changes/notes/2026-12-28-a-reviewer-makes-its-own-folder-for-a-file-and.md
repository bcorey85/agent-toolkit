---
type: "Change"
change_type: "fixed"
title: "A reviewer makes its own folder for a file and deletes nothing"
description: "A reviewer that needs a file makes a new folder of its own, leaves it there and never deletes a file."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-28T13:39:31-06:00"}
seq: 25
origin: "session-report"
kind: "fix"
components: ["agent/code-reviewer", "agent/docs-reviewer", "agent/domain-language-reviewer", "agent/smell-reviewer", "agent/test-reviewer"]
evidence: ["code read"]
watches: []
test: ""
unmeasured: "The rule meter has not run on this line."
queue: "1095"
---

## Change

The shared reviewer core gains one line: make your own new folder with `mktemp -d` for a file you need, leave it there, never delete a file. The five reviewer agents are rebuilt from it. The domain-language pack still forbids writing any file.

## Evidence

A reviewer subagent's cleanup glob in the shared scratch folder removed the calling session's files.

## Result

Not measured. No arm has run with and without the line.

## Watch

Nothing.

## Back-out

Revert the commit.
