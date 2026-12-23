---
type: "Change"
change_type: "fixed"
title: "A test run under timeout gets the memory cap added"
description: "The memory cap hook adds the cap in front of `timeout <duration> <test command>`, alone or in a chain, where it used to block the call."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T20:34:59-06:00"}
seq: 14
origin: "hillclimb"
kind: "fix"
components: ["script/inline-interpreter-hint", "script/memory-cap-scope"]
evidence: ["transcript read"]
watches: []
asked: "2026-12-22T20:30:22-06:00: after a report that listed the six problems, this one among them, the user asked for all of them to be fixed"
test: ""
---

## Change

`memory_cap_scope.capped_command` treats a leading `timeout <duration>` with no options as part of a plain test step. The cap goes in front of it. `timeout` with options, and every other wrapper, is still blocked. No new test: the defect cost a retry and lost nothing.

## Evidence

Seen in one user session of 2026-12-22, read by /hillclimb.

## Result

The recorded blocked command (`timeout 110 python3 -m unittest discover ... | tail -5; ls ...; ruff check ...`) now comes back with the cap in front of `timeout`. `timeout` before `sudo`, `env`, `/tmp/evil/pytest` or another repo's `tests/run.sh` still gives no rewrite.

## Watch

-

## Back-out

Revert this commit.
