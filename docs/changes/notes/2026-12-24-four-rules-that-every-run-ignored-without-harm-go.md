---
type: "Change"
change_type: "changed"
title: "Four rules that every run ignored without harm are gone"
description: "No ban on piping check output, no demand that the reply is the text of stop.md, no named tool for the review loop's state file, no demand for the edit tools in /code."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T20:28:00-06:00"}
seq: 29
origin: "work-count"
kind: "user-rule"
asked: "2026-12-24: the user accepted that 2.0.0 ships this change without proof, and that work on the flow goes on after it"
components: ["skill/code", "skill/coder-core"]
evidence: ["user rule", "work log"]
watches: []
unmeasured: "No run has used the new text yet."
---

## Change

- `skills/coder-core/SKILL.md`: the ban on piping check output to `head`, `tail` or `grep` is gone. "Redirect full output to a log, inspect with Read or `rg`" stays as it was.
- `skills/code/SKILL.md`: the reply at a phase stop is no longer the text of `stop.md`. Both hold every uncertain point and every ask.
- `skills/_shared/review-loop.md`: the state file is still written after each step, with any tool. A review fork still uses the Write tool, as `fork-runner.md` says.
- `skills/code/SKILL.md` step 2: the main session no longer has to edit repo files with the edit tools. The coder agent's own rule stays, and so does every hook.

## Evidence

Three runs of the leaner flow on three apps ignored all four rules. Piping cost one repeated test run of seconds. In the ten phase stops read on two of the apps, the reply said the same as `stop.md` in other words. The tool used for the state file changed nothing.

Edit tools: auto mode itself tells Claude to make small file changes through Bash. The comment check, run afterwards on the lines added by six finished builds (four of the leaner flow, two with only the plan), would have stopped none. A shell edit still passes the Bash checks, but not the checks that run on Write and Edit.

The runs show this for the main session on Opus only. The ban alone was never tested on the Sonnet coder, which reads the same line. The agent-evals finding `2026-12-18-cutting-three-coder-core-items-makes-the-sonnet` cut the ban together with the log line: the coder then logged its checks in 0 of 17 runs, against 11 of 17. The log line stays. The user ruled on 2026-12-24 that this ban, the matching reply and the named tool go; the orchestrating session passed the ruling on, and ruled on the edit tools itself.

## Result

No hook, gate or script changes. No script reads the reply against `stop.md`, and the scripts that look at the state file look only at whether it is there and when it was written.

## Watch

- Does the coder still write its check output to a log?

## Back-out

Revert the commit.
