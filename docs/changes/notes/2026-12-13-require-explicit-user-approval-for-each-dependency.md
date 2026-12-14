---
type: "Change"
change_type: "changed"
title: "Require explicit user approval for each dependency change"
description: "Carry the exact dependency decision from planning through implementation and repairs, without asking again for authorized work."
generated: {"by": "openai-codex/gpt-6.3-astra", "at": "2026-12-13T19:39:24-06:00"}
seq: 13
origin: "user"
kind: "user-rule"
components: ["rule/global-claude-md", "skill/eng-spec", "skill/code", "agent/review-loop"]
evidence: ["user preference", "procedure run"]
watches: []
asked: "2026-12-13: The user requires explicit approval before changing production or development dependencies and approved updating the global rule. Reusing an unchanged dependency or an approval for that exact change needs no further ask."
proof: ["Manual approval walkthrough using a transitive dependency promoted to a direct development dependency, a new type checker and an unchanged test runner. On a synthetic plan coder_packet.py selected the Dependencies range only with a phase citation. This checks range selection, not native agent compliance."]
unmeasured: "The meter sees assistant requests and the final tree, not the full sequence of user rulings and successful changes across planning, repairs and resume. A clean manifest diff cannot distinguish authorized work from abstention or a reverted edit."
queue: "600"
---

## Change

`claude/.claude/CLAUDE.md` requires the user's approval for the specific dependency change, not just a new package. `claude/.claude/skills/code/SKILL.md` holds work missing required approval and passes the ruling and its source to affected coders, including on repairs.

`claude/.claude/skills/_shared/review-loop.md` supplies approval and source directly in the fix packet when absent from the notes. A phase repair reads only its phase, not the plan's shared dependency section.

`claude/.claude/skills/eng-spec/phases/3-scope.md` distinguishes a simple configuration choice from permission. `claude/.claude/skills/eng-spec/phases/5-decisions.md` uses the existing protected decision path. `claude/.claude/skills/eng-spec/phases/6-finalize.md` applies it even when planning skipped the decision walk. `claude/.claude/skills/eng-spec/phases/6b-review.md` rechecks changes in revisions. `claude/.claude/skills/eng-spec/templates/spec-template.md` puts the ruling source in the section each affected phase cites.

## Evidence

A package already in a lockfile can still become a new direct dependency. A ticket naming it and a delegated design decision do not establish specific approval. Conversely a new test command can use an existing runner without changing the dependency at all.

## Result

Manual walkthrough: hold the direct dependency and new type checker, not the unchanged runner. Carry an explicit approval through the same repair; a different version outside its scope needs a new decision. The packet selected lines 3–6 of the sample plan with the citation, only the phase itself without it. Live code dispatch uses skill prose, not that utility. No dependency changed.

## Watch

Revisit a silent dependency change, an approval lost across a handoff, or a repeated request for the same authorized action.

## Back-out

Restore the previous package, planning and tradeoff instructions together.
