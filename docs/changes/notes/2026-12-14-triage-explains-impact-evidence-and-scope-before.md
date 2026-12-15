---
type: "Change"
change_type: "changed"
title: "Triage explains impact, evidence and scope before recommending a route"
description: "The triage report explains what happens now, the expected change, evidence, file responsibilities, estimate, risks and an observable check."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-14T22:49:13-06:00"}
seq: 8
origin: "user"
kind: "procedure-rule"
components: ["skill/triage"]
evidence: ["procedure run", "user ruling"]
watches: []
asked: "2026-12-14: The user approved the expanded report shown for #680 and asked to merge it before the work release."
proof: ["2026-12-14: scratch/696-smoke.py checked the hand-written #680 walk-through against Step 4, compared Steps 1–3 and 5 with 83abf3ac, and ran detect_triage_route on the report with four route lines. All four returned COMPLIED."]
queue: "696"
---

## Change

`claude/.claude/skills/triage/SKILL.md` Step 4 replaces the six-line estimate with a short report using one concrete example. It explains the impact, evidence, expected change, size and confidence, file responsibilities, material trade-offs and risks, a verification check and the reason for the route.

## Evidence

The original queue-ranking estimate named two files but gave the reader no way to tell why comment counts mattered or how to recognize a fix.

## Result

The #680 walk-through contrasted interview checkpoints with a new report, identified each file’s role and described the ranking check. The read-only limits, sizing rules and handoff are unchanged.

## Watch

-

## Back-out

Restore the preceding Step 4 template.
