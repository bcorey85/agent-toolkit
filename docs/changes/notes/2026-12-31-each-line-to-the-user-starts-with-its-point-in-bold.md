---
type: "Change"
change_type: "changed"
title: "Each line to the user starts with its point, in bold"
description: "One line in display.md. In 18 metered replies it moved the share of points that open their line in bold from 9 to 63 percent, but one reply of nine keeps to it on every line."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-31T17:45:00-06:00"}
seq: 9
origin: "user"
kind: "user-rule"
components: ["shared/display"]
evidence: ["user rule", "rule meter"]
watches: []
proof: []
asked: "2026-12-31: the user approved this line in these words, after the same form in the breakdown page and the phase stop"
unmeasured: "Replies in the middle of long work, and replies with asks. The task is one message about six findings, with no tool call."
searched: {"by": "rg over skills, agents and display.md for bold, first words and lines that open a message", "others": ["skills/architect-core/SKILL.md stays: the page has the same rule with its own examples", "skills/code/SKILL.md stays: the stop names its own heads"]}
queue: "1152"
---

## Change

- `display.md` § One Screen opens with: start each line with the point, in bold; details go right.

Files: `claude/.claude/display.md`.

## Evidence

The user, 2026-12-31. Rule meter DL14 of agent-evals, its scorer written and sealed by another session.

## Result

Nine replies with the line and nine without, on Opus 5.6, three for each of three ways to end the request. 2.04 dollars.

| | on | off |
|---|---|---|
| Points that open their line in bold, mean share | 63 % | 9 % |
| Replies that keep to it on every line | 1 of 9 | 0 of 9 |

- **The line moves the reply** by the bar set before the runs: at least 33 points more, and no way of asking goes the other way.
- **It does not reach its goal.** Most replies still have a line that opens with a bare name, such as `**Barcode printer:**`, and says the point after it.
- **Weakest** when the user says that they will skim first: 33 to 50 percent of the points.

## Watch

Labels in bold, such as `**Card reader:**`, where the point should stand.

## Back-out

Revert the commit.
