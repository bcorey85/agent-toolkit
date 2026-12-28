---
type: "Change"
change_type: "fixed"
title: "Reviewers and the review loop no longer hold rules they cannot both obey"
description: "Seven pairs of contradicting rules in the reviewer texts and the review loop are ended by narrowing or deleting one side of each."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-27T23:39:30-06:00"}
seq: 13
origin: "session-report"
kind: "fix"
asked: "2026-12-27T23:56-06:00: the user said yes to pushing the ten rule-pair edits of #1087, opening the pull request and merging it into master, with that yes as the ruling on the texts on hold"
components: ["agent/review-loop", "agent/code-reviewer", "agent/test-reviewer", "agent/smell-reviewer", "agent/docs-reviewer", "agent/domain-language-reviewer", "skill/review"]
evidence: ["code read"]
watches: []
queue: "1087"
---

## Change

Numbers are those of agent-evals #1087.

- **2** `claude/.claude/agents/code-fork.md`: the fork never writes code itself; the formatter run and the put-back that Step 5 of the review loop orders are named as its only changes to tracked files. `claude/.claude/skills/review-run/SKILL.md` and `claude/.claude/skills/review-findings/SKILL.md` no longer repeat the ban, and the loop's own "never edit" names the same two exceptions. The rollback after a removed guard stays as it was.
- **5** `claude/.claude/skills/_shared/reviewer/packs/code.md`: a read that the prompt asks for joins the standing exceptions to "stay in scope".
- **6** `claude/.claude/skills/_shared/reviewer/core.md`: the sentence that put the codebase's precedent above the text of a written rule is gone. The check of a rule's own exemption stays. The same clause is gone from `claude/.claude/skills/_shared/reviewer-calibration.md`.
- **7** `claude/.claude/skills/_shared/reviewer/packs/test.md`: an added expected value that no ticket, criterion, plan line or derived intent backs is an `ask` (`UNVERIFIABLE`) and nothing else. It left the never-graded list and the meaning of `PINS-BUG`, and holds in every scope but `cull-all`. A changed expectation in an older test still goes by step 3.
- **14** `claude/.claude/skills/_shared/review-loop.md`: a fresh agent for every step but Step 4's two retries (an unread diff, a wrong label).
- **15** `claude/.claude/skills/_shared/reviewer/core.md`: a reviewer follows Safety Rails first and skips only a step that this leaves undone. A blocked read of a credential or `.env` file is never tried another way.
- **17** `claude/.claude/skills/_shared/reviewer/core.md`: `cd <path> && <command>`, or `git -C` and absolute paths when chains are refused. The chained examples in skills stay: in the main session `orchestration.md` already rules for the worktree guard.

Built again from these: `claude/.claude/agents/code-reviewer.md`, `claude/.claude/agents/docs-reviewer.md`, `claude/.claude/agents/domain-language-reviewer.md`, `claude/.claude/agents/smell-reviewer.md`, `claude/.claude/agents/test-reviewer.md`.

## Evidence

The two texts of each pair read side by side by three agents, listed on #1087. No failure observed. For 2, the write gate was given the fork's put-back and formatter commands: it lets both pass and still refuses a redirect into the tree.

## Result

Each of these pairs has one answer. Not measured; the cuts are tested together under #1087 and #794.

## Watch

Nothing.

## Back-out

Revert the commit.
