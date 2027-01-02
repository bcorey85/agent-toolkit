---
type: "Change"
change_type: "changed"
title: "A close leaves a copy alone when the branch touched none of its places"
description: "A close has an end for a copy or a bad name in older code alone: it stays and is counted."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2027-01-01T23:29:00-06:00"}
seq: 8
origin: "work-count"
kind: "user-rule"
components: ["skill/close-branch"]
evidence: ["four sessions on one list", "work count"]
watches: []
asked: "2027-01-01T23:29-06:00: approved the exact wording of the new end, on condition that its test came out well; it did"
proof: ["2027-01-01-with-an-end-for-older-copies-two-closes-agree-on-a"]
searched: {"by": "a fresh agent read the skills, agents, scripts, README and docs for other lists of ends and other rules on older code", "others": ["claude/.claude/skills/_shared/rules/repeat-reach.md stays: the coder reads it while building and never reads the close", "claude/.claude/skills/_shared/rules/who-rules.md stays: it sends code the branch has no part in to Tradeoff decisions", "claude/.claude/skills/code/SKILL.md stays: Tradeoff decisions rules defects, not the two lists", "claude/.claude/skills/_shared/reviewer/copies-and-names.md stays: it grades an item, the close gives it its end", "README.md joined: it still said that the next problem ends the stop page"]}
queue: "1162"
---

## Change

`claude/.claude/skills/close-branch/SKILL.md`: an item of the two lists ends as `older` when the branch added or changed none of its places. Its row has `actioned=none`, and the page gives one count for all of them. Before, no end was true for it, so a close repaired it or wrote a false reason.

## Evidence

On one small change at work, one close ended 34 items as fix and another 4.

## Result

Four fresh sessions decided one list of 45 items. With the line: 4 and 4 fixes, 40 and 40 older, the same 45 ends. Without it: 38 and 39 fixes. No copy with a side in the change ended as older. One change and one list; no repair was made. The row value and the single count were added after that run.

## Watch

Does a close ever give this end to a copy with a side in the change?

## Back-out

Revert the commit.
