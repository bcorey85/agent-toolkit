---
type: "Change"
change_type: "fixed"
title: "Use the same plan for phase ticks, refactor and verification"
description: "Tick ignores fenced examples and branch-prep reads the plan selected by folder validation."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-19T11:45:48-06:00"}
seq: 3
origin: "user"
kind: "fix"
components: ["skill/code", "skill/refactor", "agent/plan-verifier"]
evidence: ["user request"]
watches: []
test: ""
queue: "808"
---

## Change

Share Phase Status rows, plan selection and ticket classification. Partition unchecked items once per checklist. Concentration owns its verdicts, rendering and recap checks.

## Evidence

On a valid plan with a fenced copy of Phase 1, tick reported two occurrences. With both names in an ignored folder, branch-prep chose plan.md instead of spec.md.

## Result

Tick changes only the real checkbox. Branch-prep reads spec.md first and finds a lone legacy plan. Existing recaps need no migration.

## Watch

-

## Back-out

Revert this change.
