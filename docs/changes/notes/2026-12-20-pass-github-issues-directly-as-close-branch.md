---
type: "Change"
change_type: "changed"
title: "Pass GitHub issues directly as close-branch criteria without 00-ticket.md"
description: "Update close-branch procedure to pass GitHub issue refs directly as criteria without writing 00-ticket.md."
generated: {"by": "antigravity/gemini", "at": "2026-12-20T18:48:42-06:00"}
seq: 9
origin: "session-report"
kind: "procedure-rule"
components: ["skill/close-branch"]
evidence: ["session-report"]
watches: []
proof: ["Live close-branch run on fix/829-844-850-866-credit-targeted (7916c18b): verifier_rows.py record returned PASS and loop_credit recorded branch-exit credit without writing 00-ticket.md"]
queue: "866"
---

## Change

Updated `claude/.claude/skills/close-branch/SKILL.md` so ticket-only GitHub issue runs pass issue refs directly as `<criteria>` instead of running `queue_ticket.py` to write `00-ticket.md` into the repo.

## Evidence

Live dogfood run on `fix/829-844-850-866-credit-targeted` (`7916c18b`): `verifier_rows.py record` returned `{"criteria": "PASS", "gaps": 0, "deferred": 0}` and `loop_credit.py record --criteria-run --scope branch-exit` returned `{"credit": "recorded"}`.

## Result

Plan-less GitHub issue branches record verifier and loop credit without polluting the repo with `00-ticket.md`.

## Watch

-

## Back-out

Revert the `SKILL.md` line and `docs/rule-anchors.md` hash.
