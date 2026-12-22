---
type: "Change"
change_type: "changed"
title: "The hand-back gate checks format, its run is reused, and the coder runs only its own tests"
description: "A phase coder's hand-back runs the phase check's format step, the phase check reuses the hand-back run on the same tree, and the coder runs only the tests it changed and those of the code it changed."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T14:48:33-06:00"}
seq: 6
origin: "user"
kind: "user-rule"
components: ["skill/code", "script/coder-gate"]
evidence: ["user rule"]
watches: []
test: ""
asked: "2026-12-22T14:29:41-06:00: approved by the user (reuse a passed test run, check format in the hand-back gate, limit the coder to tests of the code it changed)"
proof: []
unmeasured: "No run has used the new test-scope line or the format step yet; ships on the user's ruling."
overlap: "none: the 2026-12-22 lint-and-changed-test-files change set what the gate runs; this one sets what the coder runs while working"
queue: "962"
---

## Change

`gate_env.py` ignores three session variables when it compares two runs and removes the inherited `RIPGREP_CONFIG_PATH` from check commands. `coder_gate.py` runs the phase check's pre-commit step, or its fallback, at hand-back; a pre-commit that breaks by itself is named without a denial. Rule file: `claude/.claude/skills/code/SKILL.md`, the coder packet.

## Evidence

r1-T14: the phase check repeated 25 of 76 gate commands on an unchanged tree, format failures after hand-back cost about 12 minutes, and the coders' own test runs took about 97 minutes.

## Result

Built; not yet timed on a run.

## Watch

-

## Back-out

-
