---
type: "Change"
change_type: "changed"
title: "The one-screen rule leaves out a subagent's report"
description: "The rule that every message to the user fits one screen says that a subagent's report to the session that started it has no such limit."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-30T07:22:28-06:00"}
seq: 2
origin: "user"
kind: "user-rule"
components: ["rule/display", "shared/fork-runner"]
evidence: ["user rule", "home evidence"]
watches: []
asked: "2026-12-30: the user approved this one line, passed on by the lead session of agent-evals #1102"
proof: ["agent-evals #1102, the draft copy-reviewer on two finished changes, two looks each, without and with a sentence that lifts the limit for its list: 36.0 and 43.0 items a look, 14.0 and 16.75 known problems found a look"]
unmeasured: "That the one-screen rule caused the shorter lists is likely and not shown: the runs lifted the limit in the reviewer's own text, not in display.md. No other reviewer was run with the new line."
searched: {"by": "the session that wrote the line, with git grep", "others": ["skills/_shared/fork-runner.md joined: a fork is a subagent, so its stop is now named a message to the user", "skills/close-branch/SKILL.md stays: its last message goes to the user"]}
queue: "1102"
---

## Change

`claude/.claude/display.md` § One Screen gets one line: a subagent's report to the session that started it has no such limit.

`claude/.claude/skills/_shared/fork-runner.md` calls the final stop text a message to the user, so a fork's stop keeps the limit.

## Evidence

User rule. The global rules load into every subagent too, so a rule on messages to the user reaches a reviewer whose report only a session reads.

## Result

Not run with this line. The runs that led to it lifted the limit in one reviewer's own text.

## Watch

Longer reports from every subagent, and what they cost the session that reads them.

## Back-out

Revert the commit.
