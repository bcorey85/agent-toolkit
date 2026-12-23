---
type: "Change"
change_type: "changed"
title: "Review names its arguments once and callers start review-findings directly"
description: "The /review skill text holds its arguments once, not six times, and /cc and /pr-comments call review-findings without loading /review first."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T20:34:54-06:00"}
seq: 11
origin: "hillclimb"
kind: "procedure-rule"
components: ["skill/review", "skill/review-findings", "skill/cc", "skill/pr-comments"]
evidence: ["transcript read"]
watches: []
asked: "2026-12-22T20:30:22-06:00: after a report that listed the six problems, this one among them, the user asked for all of them to be fixed"
proof: ["2026-12-22: a subagent followed the new /cc text for one change comment; its output shows a Skill call to review-findings with args that start with findings=, then code_relay.py after the hand-back"]
unmeasured: "The run wrote the Skill call and did not send it. The token saving was not measured."
---

## Change

`skills/review/SKILL.md` keeps the argument placeholder only under Arguments. `/cc` and `/pr-comments` call `review-findings` and state the relay step in their own text.

Rule files: `claude/.claude/skills/review/SKILL.md`, `claude/.claude/skills/review-findings/SKILL.md`, `claude/.claude/skills/cc/SKILL.md`, `claude/.claude/skills/pr-comments/SKILL.md`.

## Evidence

Seen in one user session of 2026-12-22, read by /hillclimb.

## Result

A long findings list is loaded once by `/review`, and not at all by it from `/cc` or `/pr-comments`.

## Watch

-

## Back-out

Revert this commit.
