---
type: "Change"
change_type: "security"
title: "Require a Pi Bash safety decision"
description: "Pi blocks Bash tool calls when its required safety check fails or requests unattended confirmation."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-19T09:41:04-06:00"}
seq: 1
origin: "session-report"
kind: "fix"
components: ["script/bash-safety-gate"]
evidence: ["Pi SDK missing-gate regression", "Pi 1.10.0 discovery and inert decision replay"]
watches: []
test: "tests/pi-bash-safety-gate.test.mjs::Pi blocks Bash before execution when the required safety gate is missing"
queue: "798"
---

## Change

Pi runs the existing Bash safety executable once from a tool-call extension instead of the optional pi-hooks runner. A failed or incomplete check blocks execution. Silent success and explicit permission still defer to other guards. An ask requires approval, never prompts without a UI or in a headless lane, and expires after 25 seconds over RPC. Ordinary terminal confirmations have no new timer.

## Evidence

With the gate missing, the installed Pi SDK ran a harmless marker command before the change and blocked it afterward. A separate 24-case replay used normal extension discovery, pi-hooks 0.3.0, inert subprocess decisions and simulated UI responses. The gate timeout blocked at 25 seconds. Failed input delivery, malformed or excessive output, denials and unattended asks blocked. Permits passed and a separate guard could still veto a call.

## Result

A missing or stalled safety check no longer lets a Bash call proceed. The shared rules, Git discipline and other Pi hooks are unchanged. The new handler replaces the prior invocation rather than adding a second process.

## Watch

-

## Back-out

Revert the extension and restore the original Bash registration together.
