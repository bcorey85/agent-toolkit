---
type: "Change"
change_type: "removed"
title: "stale_prose.py is deleted"
description: "stale_prose.py, its tests and the two source_text helpers only it used are gone."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-23T23:39:41-06:00"}
seq: 21
origin: "user"
kind: "user-rule"
components: ["script/stale-prose"]
evidence: ["census"]
watches: []
asked: "2026-12-23: cut the stale prose script, ruled at 23:35:40 -06:00"
queue: "1055"
---

## Change

`code/stale_prose.py` and its tests are deleted. `literals_of` and `mask_literals` in `lib/source_text.py`, which only it called, go with their two tests.

## Evidence

census: 2 subagent runs since 2026-08-31 in the work logs, and no live caller.

## Result

No behavior changes: nothing called it.

## Watch

-

## Back-out

Revert the commit.
