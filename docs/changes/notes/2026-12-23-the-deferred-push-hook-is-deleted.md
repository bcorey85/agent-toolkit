---
type: "Change"
change_type: "removed"
title: "The deferred-push hook is deleted"
description: "The PreToolUse hook that listed a branch's deferred findings before a push is gone."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-23T23:39:43-06:00"}
seq: 22
origin: "user"
kind: "user-rule"
components: ["script/deferred-push-check"]
evidence: ["census"]
watches: []
asked: "2026-12-23: cut the deferred push hook and its two settings entries, ruled at 23:35:40 -06:00"
queue: "1055"
---

## Change

`review/deferred_push_check.py`, its tests and its two hook entries in `settings.json` are deleted. `tools/deferred_findings.py`, which `/close-branch` runs, stays.

## Evidence

census: the hook matched 28,249 events since 2026-11-22 in the work logs and printed 0 messages.

## Result

A push or `gh pr create` runs one hook less.

## Watch

-

## Back-out

Revert the commit.
