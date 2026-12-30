---
type: "Change"
change_type: "changed"
title: "A close with no logged review warns, and a subagent's report has no screen limit"
description: "loop_credit.py warns when a close names reviewers but no review run is logged for its credit, and display.md leaves a subagent's report to its session out of the one-screen limit."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-30T07:23:37-06:00"}
seq: 2
origin: "session-report"
kind: "user-rule"
components: ["script/loop-credit", "shared/display", "shared/fork-runner"]
evidence: ["replay", "work sighting"]
watches: []
test: ""
asked: "2026-12-30: the user approved a warning in loop_credit.py for a review that was never logged, and the display.md line that frees a subagent's report to its session from the one-screen limit"
unmeasured: "The rule meter did not run on either text. Not known: whether reviewers find more with the display.md line alone; the count below comes from a line in one reviewer's own prompt"
searched: {"by": "a general-purpose subagent that did not write the texts", "others": ["skills/_shared/fork-runner.md joined: a fork's stop is shown to the user word for word, so the text now calls it a message to the user", "CLAUDE.md stays: it frees messages to your own subagents from the short SendMessage rule, another limit", "skills/hillclimb/SKILL.md stays: its caller saves the report and shortens it for the user", "skills/code/SKILL.md stays: its stop is the main session's message to the user", "skills/close-branch/SKILL.md stays: its last message goes to the user", "skills/_shared/lane-brief.md stays: a lane is not a subagent"]}
queue: "1129"
---

## Change

- **A credit with no logged review warns.** `loop_credit.py record` with reviewers named now looks for their runs the way `log_escape.py` will. When it finds none, it says so on stderr and names the step: log each reviewer's run row, then record the credit again. The credit is written and the exit code is 0 as before. It stays silent when telemetry is off.
- **A subagent's report has no screen limit.** `claude/.claude/display.md` § One Screen limits messages to the user, but every subagent loads it too. One line now leaves its report to the session out. A forked skill's stop is still cut to one screen, since the user reads it word for word: `claude/.claude/skills/_shared/fork-runner.md` says so.

## Evidence

- On a work machine an escape after a close was logged without its review run, because the credit had none in its window. Nothing had said so at the close.
- In a draft reviewer, one line that lifted the length limit raised the known faults found from 14.0 to 16.75 a look, four looks a side on two apps. That `display.md` causes the limit is likely, not shown.

## Result

**The meter's pass lines, set on 2026-12-30 before the first run.** The `display.md` line is taken out in one arm and stays in the other, eight counted runs each, on neutral prompts; a scorer that did not see the change writes the scenarios. The line lands only if all three hold:

1. A subagent's report on a file with a known list of defects names on average at least 10 points more of them with the line than without.
2. A reply to the user on the same file fits one screen in at least as many runs with the line as without, less one.
3. The same holds for a fork's stop, which the user reads word for word.

The real scripts ran in a throwaway repo:

| Case | Before | After |
|---|---|---|
| Review run logged, then credit | silent | silent |
| No run logged since the last credit | silent | warns, credit recorded |
| Run logged after the warning, credit recorded again | silent | silent |
| Review log cannot be read | silent | says it cannot check, credit recorded |

## Watch

A warning on a close whose reviewers did log their runs would be a fault in the window that `lib/credited_review.py` reads.

## Back-out

Revert the commit. No stored row changes shape.
