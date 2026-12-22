---
type: "Change"
change_type: "changed"
title: "One home for the severity rules: the reviewer core"
description: "The severity rules live only in the reviewer core and packs: severity-core.md and severity-packs/ are deleted, and the label check, /peer-review and every skill that grades a finding read the reviewer files."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-21T21:41:10-06:00"}
seq: 8
origin: "user"
kind: "procedure-rule"
components: ["agent/code-reviewer", "agent/smell-reviewer", "agent/docs-reviewer", "agent/test-reviewer", "agent/domain-language-reviewer"]
evidence: ["user rule", "procedure run"]
watches: []
test: ""
asked: "2026-12-21: asked by the user (one file per rule, never a second copy; go on #908)"
proof: ["2026-12-21: a code-reviewer and a docs-reviewer were run on this branch with the new prompt line and no --rules call; both gave each finding a valid rule ID and passed check-labels --finding with exit 0. The code-reviewer's report says it graded by the Severity section and Pack rules in its own instructions; the docs-reviewer's does not say which text it graded by."]
unmeasured: "No bench ran the live review loop with one ladder in place of two; the built reviewer agents are byte-identical, and what leaves is a second, older wording of the same rules."
overlap: "none: 2026-12-21-shared-reviewer-core-cut-from-2-207-to-1-422-words changed the core's text; this note changes no reviewer agent and removes the other copy"
queue: "908"
---

## Change

- Deleted: `claude/.claude/skills/_shared/severity-core.md`, `claude/.claude/skills/_shared/severity-packs/code.md`, `claude/.claude/skills/_shared/severity-packs/smell.md` and `claude/.claude/skills/_shared/severity-packs/test.md`. The same rules stay in `reviewer/core.md` and `reviewer/packs/`, which the built agents carry. The two lines written for bench graders (the `not-a-bug` verdict and the bench's facts file) go; the agent-evals grading protocol holds them.
- `claude/.claude/scripts/lib/review_row_vocab.py` reads the rule IDs from the reviewer core and packs. `check-labels --rules` is gone.
- `claude/.claude/skills/_shared/review-loop.md`: the reviewer prompt no longer sends each reviewer to print the old ladder and pack; a reviewer grades by the ones in its own instructions.
- `claude/.claude/skills/_shared/severity-packs/peer.md` moves to `claude/.claude/skills/peer-review/comment-bar.md`; only `claude/.claude/skills/peer-review/SKILL.md` reads it.
- Now point at the reviewer core and packs: `claude/.claude/agents/plan-verifier.md`, `claude/.claude/skills/close-branch/SKILL.md`, `claude/.claude/skills/escape/SKILL.md`, `claude/.claude/skills/review-findings/SKILL.md`, `claude/.claude/skills/test-audit/SKILL.md`, `claude/.claude/skills/audit/review.md`, `claude/.claude/skills/_shared/refactor-rows.md`, `claude/.claude/skills/_shared/reviewer-calibration.md` and `opencode/.config/opencode/agents/code-reviewer.md`.

## Evidence

The user ruled one reviewer core plus a pack per reviewer, one file per rule (2026-12-21). The same edit had to be made in both copies twice that day.

## Result

- `build_reviewers.py --check` passes with no agent rebuilt: the five reviewer prompts do not change.
- The defined rule IDs are the same set before and after.
- A rule ID's text is found in one source file, plus the agents built from it.

## Watch

Must-fix catches and escapes per credited branch in the work logs, against the weeks before.

## Back-out

Revert this change to restore the second copy and `check-labels --rules`.
