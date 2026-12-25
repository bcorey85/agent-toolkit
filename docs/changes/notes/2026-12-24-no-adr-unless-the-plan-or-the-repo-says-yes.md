---
type: "Change"
change_type: "changed"
title: "A close writes an ADR only when the plan or the repo says yes"
description: "With no ADR line in the plan and no setting for the repo, the answer is no. A close for the user no longer asks."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T21:05:00-06:00"}
seq: 31
origin: "user"
kind: "user-rule"
asked: "2026-12-24: the user accepted that 2.0.0 ships this change without proof, and that work on the flow goes on after it"
components: ["skill/close-branch", "skill/eng-spec", "script/close-state", "script/local-check"]
evidence: ["user rule", "work log"]
watches: []
unmeasured: "No close has used the new default yet."
---

## Change

- `lib/local_check.py`: the setting that counts in `~/.claude/CLAUDE.local.md` is now `ADR default (<repo name>): yes`. Without it the default is no. An old `no` entry still means no.
- `lib/close_state.py`: `prepare-cleanup` and `adr-default` take the new default from there. `check-plan` prints the default for a plan with no line, in place of refusing, so a lane does not stop. The check after a lane's tick reads the decision the same way and still refuses a changed one. An explicit line in the plan wins, as before. The checks on what may be deleted are the same.
- `skills/close-branch/SKILL.md`: a close for the user never runs `check-plan`, never asks about an ADR and never adds the line to the plan. It names an ADR only when it wrote one.
- `/eng-spec` keeps its steps. Its `check-plan` run no longer catches a missing ADR line; the default then counts. It writes the default into a new plan when nobody decided, so such a plan now says no. The template no longer shows `yes`.
- `tests/scripts/test_close_state.py` held the old default and the refusal. Its expectations follow the user's decision.

## Evidence

The user decided on 2026-12-24 that the close asks nothing about an ADR, and that with neither a line nor a setting there is none. The orchestrating session passed the decision on. In eight closes on two apps `check-plan` refused each time for the missing line, and seven of them asked the user.

## Result

With no ADR line and no setting, a close writes no ADR. Add `ADR default (<repo name>): yes` for a repo that should keep them.

## Watch

-

## Back-out

Revert the commit.
