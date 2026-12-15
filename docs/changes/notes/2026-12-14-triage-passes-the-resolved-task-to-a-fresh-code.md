---
type: "Change"
change_type: "fixed"
title: "Triage passes the resolved task to a fresh code run"
description: "A code handoff carries the repo, task and acceptance criteria even without a plan folder."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-14T22:00:57-06:00"}
seq: 5
origin: "work-count"
kind: "procedure-rule"
components: ["skill/triage"]
evidence: ["reproduction"]
watches: []
proof: ["2026-12-14, fix/675-triage-routing: resolve-task-dir.sh TOOLKIT-675 exited 4. code_launch_gate.py allowed the resolved brief with and without +fast. code_phase.py start - 1 --new-run printed NEXT: dispatch the coder with the task text as its prompt. Seven existing phase_start checks passed, including stale-stop rotation and new-run record replacement."]
queue: ["675", "674"]
---

## Change

Offer and invoke `/code` with a fresh plain task. Include the absolute checkout, resolved details, constraints, supplied acceptance criteria and any key. Keep `+fast` for XS.

## Evidence

The resolver found no plan for the key. The launch gate accepted both plain-task forms and the no-plan start directed dispatch with the task text.

## Result

The coder can start from the issue itself without treating it as feedback on an earlier stop.

## Watch

-

## Back-out

Revert the handoff in Step 5 of `/triage`.
