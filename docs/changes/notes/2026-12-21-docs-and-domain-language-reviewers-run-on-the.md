---
type: "Change"
change_type: "changed"
title: "Docs and domain-language reviewers run on the shared reviewer core"
description: "The docs reviewer takes the shared core with #892's C (no restraint essay, no leave-it-out rule), and the domain-language reviewer becomes the shared core plus a domain-language duty pack, so every diff reviewer runs on one core."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-21T08:35:00-06:00"}
seq: 3
origin: "user"
kind: "user-rule"
components: ["agent/docs-reviewer", "agent/domain-language-reviewer", "agent/code-reviewer", "agent/smell-reviewer", "agent/test-reviewer"]
evidence: ["user rule"]
watches: []
unmeasured: "No bench has run the docs or domain-language pack on the C core; ships on the user's ruling."
test: ""
proof: []
asked: "2026-12-21: asked by the user (core plus packs is the model for all reviewers; the standalone reviewers go)"
overlap: "none: the same-day core-and-packs note changed the code and smell seats and gave docs the P core; this note gives docs the C core and moves domain-language onto it"
queue: "892"
---

## Change

- `claude/.claude/agents/docs-reviewer.md`: its core is replaced by the code and smell reviewers' core (#892's C: no restraint essay, no leave-it-out rule, an out-of-duty finding stays, named for its seat). Its duty pack is unchanged.
- `claude/.claude/agents/domain-language-reviewer.md`: becomes the shared core plus a `## Duty pack: domain-language` holding its old Read and Check steps, with owned rules core:S4 and core:N and max level should-fix. The PROVISIONAL label is dropped. Model stays Haiku.
- The core lives once, in `claude/.claude/skills/_shared/reviewer/core.md`, and each reviewer's frontmatter and duty pack in `claude/.claude/skills/_shared/reviewer/packs/<name>.md`. `claude/.claude/scripts/tools/build_reviewers.py` writes `claude/.claude/agents/code-reviewer.md`, `claude/.claude/agents/smell-reviewer.md`, `claude/.claude/agents/docs-reviewer.md`, `claude/.claude/agents/domain-language-reviewer.md` and `claude/.claude/agents/test-reviewer.md` from them; `build_reviewers.py --check` (run by `tests/scripts/test_build_reviewers.py`) fails when an agent file differs from its build. Edit the core or a pack, then run the build; never edit an agent file by hand.
- The test reviewer now uses the same core. Its own lines move into its pack (the audit and ledger sentences, the tie-break never dropping a finding, its nit rule and culls as must-fix). One change in substance: a test finding outside the test duty is filed, named for its seat, where v2's core left it out. The core's nit bullet and table row gain "unless your pack sets its own nit rule".

## Evidence

User ruling 2026-12-21: the core plus packs is the model for every reviewer. The core text is the one #892's tune split ran in the code and smell seats.

## Result

Unmeasured: no bench has run these two packs on the C core.

## Watch

Docs and domain-language findings per branch, and how many are fixed, in the work logs.

## Back-out

Revert this change to restore the docs reviewer's P core and the standalone domain-language reviewer.
