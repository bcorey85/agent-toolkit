---
type: "Change"
change_type: "fixed"
title: "Triage escalates access changes rather than mentions of existing guards"
description: "Triage sizes unchanged access normally and reserves mandatory deep access review for new or changed boundaries."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-14T22:11:04-06:00"}
seq: 7
origin: "user"
kind: "user-rule"
components: ["skill/triage"]
evidence: ["user rule", "rule meter"]
watches: []
asked: "2026-12-14: Size paging and sibling reads normally when access stays the same, but require deep planning for any new or changed access boundary."
proof: ["2026-12-14-triage-keeps-paging-on-the-code-path-when-access", "2026-12-14-triage-sizes-read-only-endpoints-that-match-a"]
impact: {"metric": "quality", "before": 6, "after": 16, "unit": "correct paging routes in 16 replies across two tasks", "better": "higher", "finding": "2026-12-14-triage-keeps-paging-on-the-code-path-when-access"}
queue: "675"
---

## Change

In Step 3 of `claude/.claude/skills/triage/SKILL.md`, compare who can call, what they may do and which data they can reach. A changed boundary forces `/eng-spec` DEEP even with the same guard. A read-only endpoint matching a sibling's access skips only the new-endpoint depth trigger. New API shapes, design decisions and other triggers still count.

## Evidence

The rule meter compared the previous and revised routing instructions on Opus at the competing level. Each behavior had a separate held-out task.

## Result

Correct paging routes rose from 2/8 to 8/8 and from 4/8 to 8/8 held out. Correct sibling-read routes rose from 4/8 to 8/8 and from 2/8 to 8/8 held out. New-access controls were smoke only: 4/4 on each version.

## Watch

The meter measured routing replies, not implementation quality or time saved.

## Back-out

Restore the Step 3 overrides and depth rules from `23b10cd0`. Keep the fresh task handoff in Step 5.
