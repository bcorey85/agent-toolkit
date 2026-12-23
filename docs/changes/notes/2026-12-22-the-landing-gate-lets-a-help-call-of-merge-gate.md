---
type: "Change"
change_type: "fixed"
title: "The landing gate lets a help call of merge_gate and land_lane through"
description: "A help call of merge_gate.py or land_lane.py passes the git discipline gate, piped or chained with other steps."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T21:02:20-06:00"}
seq: 11
origin: "hillclimb"
kind: "fix"
components: ["script/git-discipline-gate"]
evidence: ["issue #980"]
watches: []
test: ""
asked: "2026-12-22T20:54:42-06:00: the user approved letting a help call of the two landing scripts pass rule 12, with real landings checked as before"
queue: "980"
---

## Change

Rule 12 passes a `python3 <main checkout's script>` step that has `--help` or `-h` as an argument of its own, wherever
the step sits in the command. Both scripts print help and return before any work when that flag is at any place.

Still refused: a help call with a variable, substitution, glob or tilde among its arguments, one behind a launcher, an
interpreter option or an assignment, one of a copy outside the main checkout, and any command where another step lands.
A coder is refused as before.

## Evidence

Three commands from one session, each refused whole for a help call. The two whose shape was replayed on the branch pass.

## Result

23 payloads run through the hook by hand, and one as a coder. The 4 help calls pass. The 19 others are refused, among
them the piped call without `--help` and `merge_gate.py <lane>; merge_gate.py --help`. The coder's help call is refused.

## Watch

-

## Back-out

Revert the commit.
