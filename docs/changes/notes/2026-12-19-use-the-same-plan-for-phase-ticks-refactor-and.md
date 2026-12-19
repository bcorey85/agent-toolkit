---
type: "Change"
change_type: "fixed"
title: "Ignore fenced phase examples and align refactor’s ignored-plan fallback with validation"
description: "Tick ignores fenced examples, and branch-prep uses folder validation's selector when it falls back to an ignored task folder."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-19T11:45:48-06:00"}
seq: 3
origin: "user"
kind: "fix"
components: ["skill/code", "skill/refactor", "agent/plan-verifier"]
asked: "2026-12-19: User selected plan-reader unification and verification handoff consolidation in the toolkit refactor"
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

Tick changes only the real checkbox. When branch-prep falls back to an ignored task folder, it uses folder validation's selector: `spec.md`, then `plan.md`, then a lone `*-05-plan.md`. Existing recaps need no migration.

## Watch

-

## Back-out

Revert this change.
