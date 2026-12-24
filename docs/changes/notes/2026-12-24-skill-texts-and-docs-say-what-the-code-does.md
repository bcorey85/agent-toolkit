---
type: "Change"
change_type: "fixed"
title: "Skill texts and docs say what the code does"
description: "Skill texts, docs and two hook messages say what the code does, and the shared +deep option is gone."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T08:48:34-06:00"}
seq: 4
origin: "user"
kind: "fix"
components: ["skill/code", "skill/close-branch", "skill/hillclimb", "skill/test-audit", "script/calibration-guard"]
evidence: ["judgment"]
watches: []
asked: "2026-12-24T10:19-06:00: the user ruled, relayed by the sessions Pulled intake and zeri, that this branch may land over the HOLD on skill/close-branch (finding 2026-12-24-the-thin-close-settles-more-acs-on-a-real-branch) once its close and CI pass"
test: ""
---

## Change

- The shared `+deep` option is dropped, because it changed nothing. A typed `+deep` is stripped. `/peer-review` keeps its own. Files: `claude/.claude/skills/_shared/modifiers.md`, `claude/.claude/skills/cc/SKILL.md`, `claude/.claude/skills/pr-comments/SKILL.md` and `claude/.claude/skills/refactor/SKILL.md`.
- With no bash grammar installed, the session start warning says that every Bash call is blocked and that the user must install the grammar.
- `/hillclimb` queues a candidate with the `--direction` option that the queue command needs (`claude/.claude/skills/hillclimb/SKILL.md`).
- `/peer-review` passes `stage: pr-human` to `/escape` (`claude/.claude/skills/peer-review/SKILL.md`).
- `claude/.claude/skills/_shared/closing-phases.md`, `claude/.claude/skills/_shared/plan-format.md`, `claude/.claude/skills/code/SKILL.md`, `claude/.claude/skills/close-branch/SKILL.md` and the `inline_interpreter_hint.py` docstring no longer contradict the step they describe.
- `/test-audit` (`claude/.claude/skills/test-audit/SKILL.md`) sends a `PINS-BUG` finding to `/review findings=` with the cull and weak findings. Before, the reviewer could report one and no step took it.
- The README states the release level by `kind`, and that the security gates always log a block. `docs/agent-evals.md` drops four parts that no longer exist.

## Evidence

A whole-repo `/reflect` audit. Each text was checked against the code it names.

## Result

Lint, the rule anchors check and the four affected test files pass. The `/test-audit` route for a `PINS-BUG` finding has not been run.

## Watch

-

## Back-out

Revert the commit.
