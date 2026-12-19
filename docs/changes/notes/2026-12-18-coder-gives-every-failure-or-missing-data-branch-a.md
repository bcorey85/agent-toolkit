---
type: "Change"
change_type: "added"
title: "Coder gives every failure or missing-data branch a result its caller can act on"
description: "A coder-core bullet makes the coder deny on a missing guard row, report an outage as retryable, surface a failed read as a failure and check an error payload before use, and stay permissive only where the contract says absence means it."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-18T20:59:08-06:00"}
seq: 1
origin: "work-count"
kind: "structured"
components: ["skill/coder-core", "agent/coder"]
asked: "2026-12-18T22:02-06:00: The user approved raising the coder-core word cap from 1310 to 1386 to fit this measured rule; a rule with measured lift raises the cap by its own size and every removal lowers it."
evidence: ["rule-meter", "work-count"]
watches: []
proof: ["2026-12-18-a-coder-core-failure-branch-rule-lifts-sonnet-s"]
unmeasured: "No work-log metric isolates failure-branch defects per coder run; proven offline on rule-meter FB01-FB08 (+50 points on tune and held-out). Opus coder and Vue stack not run."
rule_meter_family: {"family": "coder-failure-branch-d1", "status": "passed"}
overlap: "2026-12-18-a-coder-core-failure-branch-rule-lifts-sonnet-s"
queue: "796"
---

## Change

Added one bullet with five sub-items to `claude/.claude/skills/coder-core/SKILL.md` § Readability comes first, after the catch-binding bullet: every failure or missing-data branch returns a result its caller can act on (a guard whose lookup finds nothing denies; a temporary outage is retryable, never a permission or not-found error; a failed read is a failure, never an empty or zero success; check an error payload's shape before use; permissive or empty only where the contract says absence means it).

## Evidence

Four work escapes on four branches since 2026-11-23, three caught only at PR review, came from failure branches that returned a result the caller could not act on. No toolkit line carried the defensive-programming principle for this case. Rule meter, Sonnet coder, competing level, independent scorer, 8 runs per arm per split: tune on 8/8 vs off 4/8; held-out on 8/8 vs off 4/8. Two contract-permissive exception tasks held in both arms.

## Result

+50 points on both splits. All lift on TypeScript backend and React tasks (0/8 off to 8/8 on); Django tasks complied in both arms. Cost +5% (USD 3.10 vs 2.94 over 16 runs), output tokens flat.

## Watch

-

## Back-out

Remove the failure-branch bullet and its sub-items from `claude/.claude/skills/coder-core/SKILL.md` § Readability comes first.
