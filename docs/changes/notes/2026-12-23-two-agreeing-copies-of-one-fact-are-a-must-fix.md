---
type: "Change"
change_type: "changed"
title: "Two agreeing copies of one fact are a must-fix from the smell-reviewer"
description: "smell:M1 counts two or more copies of one fact, whether or not they agree, and leaves out values that are free to change apart."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-23T19:55:10-06:00"}
seq: 13
origin: "user"
kind: "user-rule"
components: ["agent/smell-reviewer", "skill/peer-review"]
evidence: ["user rule"]
watches: []
asked: "2026-12-23: the user ruled that two copies of one fact are a must-fix even when they agree today"
queue: "1036"
---

## Change

- `claude/.claude/skills/_shared/reviewer/packs/smell.md`, smell:M1: one decision or fact at two or more sites is must-fix, agreeing or not. Before, agreeing copies counted from three sites. The block of 8 lines or more is unchanged.
- The finding names the change that would have to hit every site. Values that only happen to match and are free to change apart are not one fact.
- A test's expected value is not a site: a test states the value on its own so that it can catch a wrong constant. This limit is a ruling by the orchestrating session, 2026-12-23, not by the user.
- The reuse search no longer says that a value at two agreeing sites is not a finding. Structure rule 1 states the copied block and the shared decision in one line that points to smell:M1.
- `claude/.claude/agents/smell-reviewer.md` is rebuilt from the pack.

## Evidence

User ruling, 2026-12-23.

## Result

Not tested yet. The control in rule meter scenario SM05 is one value at two agreeing sites, which this rule may now file, so the test needs a new scenario.

## Watch

-

## Back-out

Revert this change and rebuild the agent with `build_reviewers.py`.
