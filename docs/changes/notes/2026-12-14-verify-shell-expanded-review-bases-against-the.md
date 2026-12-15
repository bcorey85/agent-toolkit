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
asked: "2026-12-14: The user approved implementing, verifying and merging the #666 handback and permission fixes."
---

## Change

For the final phase of a prose review loop after a coder dispatch, both handback hooks match a recorded targeted check to the latest receipt pair in its checkout, checking the plan, phase, HEAD and tree. The fingerprint excludes notes and the log, and may also exclude the exact in-repo Markdown plan when the receipt has a phase and plan digest. The digest is checked separately when the tick relies on phase-review evidence. A planned phase still needs its tick; a planless phase can use the no-diff fallback only when no targeted check was recorded. If the latest targeted attempt failed, rerun it successfully.

The call and result timestamps must bound the receipt times for both concrete and shell-expanded bases. A matching log path, base, HEAD or tree cannot tie an untimed call to its receipt, even if only one receipt matches. Both hooks reject unverifiable receipts and explicitly ask for a rerun when call or result timestamps are missing. A receipt cannot override a concrete revision. No shell command is evaluated.

## Evidence

Before the change, both hooks rejected successful checks with a command substitution and with grouped assignments. Replaying both forms, including two planned command shapes from a local session, now passes. A non-HEAD check passes with its own receipt. Missing, incomplete, out-of-window, wrong-checkout, wrong-plan, wrong-phase, changed-tree and conflicting-base controls were refused.

## Result

A completed review can hand back without rerunning the check with a literal commit. Chained commands and a completed background check passed. Median SubagentStop time over seven local runs was 85 ms versus 8 ms for bare Python. No new hook process.

## Watch

Watch handbacks that report an unmatched targeted check, especially after shell expansion.

## Back-out

Revert the fork_review.py and full_check_receipt.py changes together.
