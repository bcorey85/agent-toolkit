---
type: "Change"
change_type: "fixed"
title: "Verify shell-expanded review bases against the targeted check"
description: "Both code-fork handback hooks use the completed check’s commit instead of resolving a shell placeholder as a Git revision."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-14T22:46:21-06:00"}
seq: 6
origin: "session-report"
kind: "fix"
components: ["script/fork-review", "script/full-check-receipt", "script/turn-end-gate", "script/coder-gate"]
evidence: ["reproduction"]
watches: []
test: ""
queue: "666"
---

## Change

To count the final phase as reviewed, both handback hooks match a recorded targeted check to the latest receipt pair in its checkout, checking the plan, phase, HEAD and tree. The tree fingerprint leaves out notes and the check log. For a planned check, it also leaves out the exact Markdown plan file whose digest is verified before the tick. A planned phase still needs its tick; a planless phase can use the no-diff fallback only when no targeted check was recorded. A failed attempt needs a successful retry.

A timestamped call bounds the receipt times. A matching log path alone cannot tie an untimed call to a receipt, so an untimed symbolic base is refused. An untimed call with a concrete base and an explicit matching log path still works when the other receipt checks pass. A receipt cannot override a concrete revision. No shell command is evaluated.

## Evidence

Before the change, both hooks rejected successful checks with a command substitution and with grouped assignments. Replaying both forms, including two planned command shapes from a local session, now passes. A non-HEAD check passes with its own receipt. Missing, incomplete, out-of-window, wrong-checkout, wrong-plan, wrong-phase, changed-tree and conflicting-base controls were refused.

## Result

A completed review can hand back without rerunning the check with a literal commit. Chained commands and a completed background check passed. Median SubagentStop time over seven local runs was 85 ms versus 8 ms for bare Python. No new hook process.

## Watch

Watch handbacks that report an unmatched targeted check, especially after shell expansion.

## Back-out

Revert the fork_review.py and full_check_receipt.py changes together.
