---
type: "Change"
change_type: "changed"
title: "code-reviewer is now bug-reviewer"
description: "The reviewer of bugs, security, contracts and query cost is called bug-reviewer. Log rows with the old name count for the same reviewer."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-30T08:31:00-06:00"}
seq: 4
origin: "user"
kind: "user-rule"
components: ["agent/code-reviewer", "agent/docs-reviewer", "agent/smell-reviewer", "agent/test-reviewer", "agent/complexity-reviewer", "agent/plan-verifier", "skill/close-branch", "skill/peer-review", "shared/review-loop", "script/log-review-finding"]
evidence: ["user rule"]
watches: []
asked: "2026-12-30: the user ruled that the reviewer checks behavior only, so its name says so and no longer reads as a reviewer of everything or as Claude Code's own /code-review (agent-evals #1133); at 09:56 that it ships with the change to the credit script and the Pi settings of both new reviewers, passed on by the lead session of agent-evals"
proof: ["Runs of 2026-12-30 in a throwaway repo: loop_credit records a close under the old and the new name, the finding log refuses the same deferred row under both, and agent-cost adds the runs of both names into one row"]
unmeasured: "No review has run under the new name yet. The prompt is the same but for the name."
searched: {"by": "a helper on Antigravity, and the session that landed it with a search of its own", "others": ["docs/agent-evals.md stays: old measurements keep the old name", "skills/_shared/reviewer/packs/bug.md stays: its rule IDs keep the prefix code, since old rows name them"]}
queue: "1133"
---

## Change

- `code-reviewer` is `bug-reviewer`: the agent, its pack, every text that sends it, the Pi settings and the tests. What it checks does not change.
- `pi/.pi/agent/settings.json` gives the copy-reviewer and the domain-language-reviewer the model, thinking level and tools of the bug-reviewer. The first had no entry, the second a weaker model and no file search.
- `scripts/lib/agent_names.py` holds the one table of old names. The finding log, the review credit, the session readers and `agent-cost` read an old name through it.
- Old changes, findings and captured fixtures keep the old name, and so do the rule IDs that start with `code:`.
- Files with changed text: `claude/.claude/agents/bug-reviewer.md`, `claude/.claude/agents/complexity-reviewer.md`, `claude/.claude/agents/docs-reviewer.md`, `claude/.claude/agents/plan-verifier.md`, `claude/.claude/agents/smell-reviewer.md`, `claude/.claude/agents/test-reviewer.md`, `claude/.claude/scripts/CLAUDE.md`, `claude/.claude/skills/_shared/review-loop.md`, `claude/.claude/skills/_shared/reviewer/packs/bug.md`, `claude/.claude/skills/_shared/reviewer/packs/docs.md`, `claude/.claude/skills/_shared/reviewer/packs/smell.md`, `claude/.claude/skills/_shared/reviewer/packs/test.md`, `claude/.claude/skills/close-branch/SKILL.md`, `claude/.claude/skills/peer-review/SKILL.md`.

## Evidence

User rule.

## Result

Not measured.

## Watch

A count by reviewer that drops to zero on the day of the change: a reader that knows only one name.

## Back-out

Revert the commit.
