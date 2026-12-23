---
type: "Change"
change_type: "changed"
title: "An agent wait lasts 150 seconds instead of 90"
description: "code_wait.py waits up to 150 s per call, so a code-fork repeats the call less often while an agent or a targeted check runs."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-23T02:59:51-06:00"}
seq: 3
origin: "hillclimb"
kind: "fix"
components: ["script/code-wait", "shared/fork-runner", "shared/review-loop", "skill/code"]
evidence: ["hillclimb item 1008", "count over 322 code-fork transcripts of seven days"]
watches: []
test: ""
queue: ["1008"]
---

## Change

`WAIT_SECONDS` in `claude/.claude/scripts/code/code_wait.py` is `BACKGROUND_AFTER_SECONDS - 30`, 150 s, for the `agent` and the `check` wait. The 90 s cap is deleted. `claude/.claude/skills/_shared/fork-runner.md`, `claude/.claude/skills/_shared/review-loop.md` and `claude/.claude/skills/code/SKILL.md` tell the fork to make each `code_wait.py` call with the Bash `timeout` set to 600000, so the 150 s wait ends in the foreground.

## Evidence

The cap was set for forks that passed a Bash timeout of 110 to 115 s. In the seven days to 2026-12-23, 770 of 813 agent waits passed 600 s and 23 had less than 150 s. 193 waits ended on `Still working`, each a turn that re-read a median of 67k cached tokens. The harness still moves a call to the background at 180 s.

The call itself stays. The orchestrating session ruled on 2026-12-23 that the item's first half, no wait on an agent launched moments ago, is cut.

## Result

Replayed on the same transcripts, `Still working` falls from an estimated 193 to 88 a week.

One real run on 2026-12-23 with a Bash timeout of 20 s: the wait went to the background, and the coder's report, with its own `PLAN-IMPACT:` line, reached the caller as a message. The `PLAN-IMPACT-RECORDS:` line was only in the command's output file. A second wait then printed nothing new for 150 s, before 90 s, and named the transcript to read.

## Watch

`bin/code_fork_polls.py` in agent-evals counts the `Still working` turns.

## Back-out

Set `WAIT_SECONDS` back to 90.
