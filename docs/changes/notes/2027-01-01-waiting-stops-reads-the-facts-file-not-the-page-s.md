---
type: "Change"
change_type: "fixed"
title: "waiting-stops reads the facts file, not the page's code"
description: "waiting-stops --answered works on a stop page that has a code line starting with the word waiting."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2027-01-01T23:14:33-06:00"}
seq: 7
origin: "session-report"
kind: "fix"
components: ["script/waiting-stops"]
evidence: ["reproduction"]
watches: []
queue: "1161"
---

## Change

`scripts/tools/waiting_stops.py`: when the facts file stands beside the page, it alone says whether the stop waits. The page is searched for a mark only when there is no such file, as on pages from before.

## Evidence

A page with the code line `waiting = 1` passed `--wait`, then `--answered` exited 1, so the stop stayed on the list after the reply.

## Result

The same page on both versions: the old one exits 1, the new one prints `not waiting`. The script's tests pass.

## Watch

-

## Back-out

Revert the commit.
