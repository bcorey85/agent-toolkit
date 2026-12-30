---
type: "Change"
change_type: "changed"
title: "A plan asks for an ADR by default, and only a tiny change opts out"
description: "With no ADR line in the plan and no setting for the repo, the answer is now yes. A tiny change, a repo that says no, or work with no plan gets none."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-30T16:54:29-06:00"}
seq: 7
origin: "user"
kind: "user-rule"
components: ["skill/eng-spec", "script/close-state", "script/local-check"]
evidence: ["user rule"]
watches: []
asked: "2026-12-30: the user wants an ADR by default, with an opt-out only for tiny changes"
unmeasured: "No plan or close has used the new default yet."
searched: {"by": "an Explore subagent that did not write the texts", "others": ["skills/close-branch/SKILL.md stays: it follows the answer that prepare-cleanup returns", "skills/adr/SKILL.md stays: its own test for a decision binds a direct /adr, not a close"]}
---

## Change

- `lib/local_check.py`: the default is yes. The setting that counts in `~/.claude/CLAUDE.local.md` is now `ADR default (<repo name>): no`.
- `lib/close_state.py`: a close with no plan writes no ADR, whatever the setting. A plan with no ADR line follows the default, so an older one now gets an ADR. An explicit line in the plan wins, as before.
- `/eng-spec` writes `no` only for a tiny change (a few lines, no design choice) and names each `no` in the handoff.
- `tests/scripts/test_close_state.py` held the old default. Its expectations follow the user's decision.

This reverses the default of 2026-12-24.

## Evidence

A plan with twelve settled decisions and their rejected alternatives still said no, because nobody had set the repo to yes and no step asked. The user noticed only at the close.

## Result

A close of planned work writes an ADR unless the plan or the repo says no.

## Watch

-

## Back-out

Revert the commit.
