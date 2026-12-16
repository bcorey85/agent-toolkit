---
type: "Change"
change_type: "fixed"
title: "Auto mode allows the /code bookkeeping scripts phase_start and loop_credit"
description: "settings.json allows phase_start.py and loop_credit.py in permissions and in the auto mode allow list, so a /code fork's start and tick steps are no longer denied."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-15T22:36:52-06:00"}
seq: 6
origin: "user"
kind: "fix"
components: ["rule/settings-json"]
evidence: ["session-report"]
watches: []
test: ""
asked: "user 2026-12-15: yes to the allow rule for #751"
proof: []
unmeasured: "The auto mode check is a model; a denial can only be seen in later /code runs."
impact: {"metric": "", "before": "", "after": "", "unit": "", "finding": ""}
---

## Change

`claude/.claude/settings.json` adds `Bash(python3 ~/.claude/scripts/code/phase_start.py:*)` and `Bash(python3 ~/.claude/scripts/review/loop_credit.py:*)` to `permissions.allow`, and one `autoMode.allow` line naming both as the toolkit's own /code bookkeeping.

## Evidence

agent-evals #751: auto mode denied `loop_credit.py record` (2026-12-14), so `plan_edit.py tick` refused and the phase could not finish, and denied `phase_start.py --new-run` (2026-12-15), so no run started and later turns built on stale notes.

## Result

Unmeasured: both scripts only write run notes and review credit; the next auto-mode /code runs show whether the denials stop.

## Watch

None: reopen agent-evals #751 on a new denial of either script.

## Back-out

`git revert` the commit.
