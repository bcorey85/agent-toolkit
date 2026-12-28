---
type: "Change"
change_type: "fixed"
title: "Planning lists a test only where the plan format wants one"
description: "The coverage sweep and the criteria drafter no longer contradict the files that say which criteria get a listed test and in which section a criterion stands."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-27T23:39:55-06:00"}
seq: 13
origin: "session-report"
kind: "fix"
asked: "2026-12-27T23:56-06:00: the user said yes to pushing the ten rule-pair edits of #1087, opening the pull request and merging it into master, with that yes as the ruling on the texts on hold"
components: ["skill/eng-spec", "agent/spec-criteria"]
evidence: ["code read"]
watches: []
queue: "1087"
---

## Change

Pairs 12 and 13 of agent-evals #1087.

- **12** `claude/.claude/skills/eng-spec/phases/6-finalize.md` step 17: the coverage sweep maps each criterion that `plan-format.md` wants a test for, no longer each behavioral one, and places every other as that file says. The builder still tests every behavior the plan states.
- **13** `claude/.claude/agents/spec-criteria.md`: a behavior from the interview's `## Intent` still becomes a criterion of the ticket, but the words "in the top section" are gone, so one that only a person can check goes under `## Manual only` like any other.

## Evidence

The two texts of each pair read side by side by three agents, listed on #1087. No failure observed.

## Result

Each criterion has one place and one rule for its test. Not measured; the cuts are tested together under #1087 and #794.

## Watch

Nothing.

## Back-out

Revert the commit.
