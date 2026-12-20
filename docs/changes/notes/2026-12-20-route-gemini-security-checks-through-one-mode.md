---
type: "Change"
change_type: "changed"
title: "Route Gemini security checks through one mode table"
description: "The Gemini adapter selects the input preparer and gate from the same table that validates the mode."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-20T10:06:19-06:00"}
seq: 7
origin: "user"
kind: "fix"
components: ["script/claude-security-adapter"]
evidence: ["judgment"]
watches: []
test: ""
queue: "860"
---

## Change

Each mode keeps its own validation. One call builds the Claude payload and runs the selected gate. The block logger supplies the adapter name.

## Evidence

Compared the old and new CLIs on 115 inputs and gate responses using inert scripts. Gate calls, output, exit status and block logs matched apart from timestamps.

## Result

The three mode names no longer need separate edits in an allowlist and a dispatch chain. Gate policy is unchanged.

## Watch

-

## Back-out

Revert the adapter refactor.
