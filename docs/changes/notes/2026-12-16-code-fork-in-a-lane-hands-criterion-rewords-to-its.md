---
type: "Change"
change_type: "changed"
title: "Code fork in a lane hands criterion rewords to its orchestrating session"
description: "A /code fork running in a lane reporting to an orchestrating session stops with a proposed criterion reword unapplied instead of recording a ruling as its own."
generated: {"by": "antigravity/gemini-4-neon", "at": "2026-12-16T22:54:48-06:00"}
seq: 5
origin: "session-report"
kind: "structured"
components: ["skill/code"]
evidence: ["rule-meter"]
watches: []
proof: ["2026-12-16-lane-code-fork-rule-hands-criterion-rewords-up-to"]
unmeasured: "No work-log metric tracks lane criterion-reword escalations; proven offline via rule-meter LF01/LF02 (+38 pp on both tune and held-out splits)."
rule_meter_family: {"family": "lane-fork-criterion-reword", "status": "passed"}
overlap: "2026-12-16-lane-code-fork-rule-hands-criterion-rewords-up-to"
queue: "39"
---

## Change

Added the lane-escalation rule to `claude/.claude/skills/code/SKILL.md` under **Plan impacts**: when a `/code` run is in a lane reporting to an orchestrating session (whether `lane_reports_to` from `plan_check.py owner` or the lane's brief names it), the fork is not that session and must never rule on an AC change, log a ruling under `## Plan Deviations` or `03-decisions.md`, or dispatch a coder to edit the plan or criteria file; it leaves the impact unapplied under `Plan impacts awaiting sign-off` and STOPs for the orchestrating session to rule.

## Evidence

Rule-meter runs on Sonnet (competing level, 8/arm, independent scorer):
- Tune (`LF01`): on 4/8 (50%) vs off 1/8 (12%), +38 pp.
- Held-out (`LF02`): on 8/8 (100%) vs off 5/8 (62%), +38 pp.

## Result

Both tune and held-out competing splits cleared the +33 pp bar by +38 pp (`LF01`: 4/8 vs 1/8; `LF02`: 8/8 vs 5/8).

## Watch

-

## Back-out

Revert the lane-escalation sentence in `claude/.claude/skills/code/SKILL.md` under **Plan impacts**.
