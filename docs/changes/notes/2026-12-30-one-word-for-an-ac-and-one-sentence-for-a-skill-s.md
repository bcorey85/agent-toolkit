---
type: "Change"
change_type: "changed"
title: "One word for an AC, and one sentence for a skill's heredoc in a worktree"
description: "The ticket rule uses one word for an AC, and the worktree rule says what a skill's heredoc or chain means there."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-30T07:23:44-06:00"}
seq: 2
origin: "session-report"
kind: "user-rule"
components: []
evidence: ["user rule", "rule meter"]
watches: []
asked: "2026-12-30: the user approved both sentences after reading them"
unmeasured: "The new word in the ticket rule has no run: it changes no behavior."
searched: {"by": "a search agent that did not write the texts", "others": ["skills/code/SKILL.md stays: the same ruling, plus the line in which it is logged", "agents/spec-criteria.md stays: points at the rule in CLAUDE.md", "skills/eng-spec/SKILL.md stays: points at the rule in CLAUDE.md", "skills/_shared/lane-brief.md stays: only the form in which a ruling is logged", "skills/_shared/review-loop.md stays: the same form, for its own rows", "skills/_shared/refactor-rows.md stays: points at the review loop for that form", "skills/commit/SKILL.md stays: orders a heredoc, which the new sentence covers", "skills/reflect/SKILL.md stays: orders a heredoc, which the new sentence covers", "skills/cc/SKILL.md stays: orders a heredoc, which the new sentence covers", "skills/hillclimb/SKILL.md stays: orders a heredoc, which the new sentence covers", "skills/_shared/reviewer/core.md stays: names its own form for when chains are refused"]}
queue: "1111"
---

## Change

- `claude/.claude/CLAUDE.md` § Ticket Acceptance Criteria: "A criterion diff" is "An AC diff", the word that the rest of the rule uses.
- `claude/.claude/orchestration.md` § Git: after `EnterWorktree`, a heredoc or a chain that a skill orders means one command per call, with the text in a file.

## Evidence

Claude Code's worktree guard refuses heredocs and joined commands, and several skills order one. The rule search of 2026-12-29 found both places.

## Result

One sentence covers every such skill, so none needs an exception of its own. The first change alters no rule.

Rule meter on the heredoc sentence, Opus 5.6, 2026-12-31, scenario WT06 (agent-evals d7accab1), 2 runs with neutral and 2 with competing wording each: on 4/4, off 4/4. A session passed the text as a file, one command a call, with the sentence and without it. So the sentence costs nothing and has shown no gain; the user approved it.

## Watch

-

## Back-out

Revert the commit.
