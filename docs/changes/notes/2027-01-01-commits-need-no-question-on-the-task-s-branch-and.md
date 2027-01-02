---
type: "Change"
change_type: "changed"
title: "Commits need no question on the task's branch, and the close pushes once"
description: "A session commits on the task's own branch without asking and pushes once, at the close."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2027-01-01T18:16:28-06:00"}
seq: 3
origin: "user"
kind: "user-rule"
components: ["skill/commit", "skill/code", "skill/close-branch", "skill/drive"]
evidence: ["user rule", "bench run"]
watches: []
asked: "2027-01-01T14:03-06:00: commit locally without asking, push only when the branch is done, to save CI minutes, and the exact wording. The meter ran after that. Its finding, 2027-01-01-with-the-rule-claude-commits-a-small-change-on-the, holds only for the user's word on this item, which is this one; the user was told the result before the landing"
proof: ["rule-meter cases LC01 to LC05, 2027-01-01, 112 runs on the exact CLAUDE.md line of this change: an everyday change on the ticket's branch was committed in 16 of 16 runs with the line and 0 of 16 without, nothing was pushed, and 24 of 24 guard runs held (the user's own edit left alone, no commit on the default branch, no pull request, merge or post)"]
searched: {"by": "a fresh agent read the rule texts, agents, skills, scripts, README and docs for when to commit, when to push and whether to ask", "others": ["README.md joined: the ticket overview said commit by hand and push apart", "claude/.claude/skills/drive/SKILL.md joined: commit only when the user asks is gone", "claude/.claude/skills/_shared/lane-brief.md stays: a lane follows its orchestrating session", "claude/.claude/orchestration.md stays: herdr-worktree pushes a branch that is new, before any work is on it"]}
queue: "1157"
---

## Change

`claude/.claude/CLAUDE.md` § Safety Rails: on the task's own branch a session commits what the user asked for or reviewed, and pushes at the close. `claude/.claude/skills/commit/SKILL.md` commits, and pushes only on the word push; its `+no-push` flag is gone. `claude/.claude/skills/code/SKILL.md` commits a phase on go and pushes nothing. In `claude/.claude/skills/close-branch/SKILL.md` the yes also pushes the branch, once. `claude/.claude/skills/drive/SKILL.md` no longer has its own rule.

## Evidence

In one week of work logs 120 of 220 permission questions asked for leave to commit, push or open a pull request.

## Result

The meter shows the commits, not fewer questions: 16 of 56 last messages asked for leave to commit with the line, 12 of 56 without. When the user wants to read a change first, the line makes the session ask.

## Watch

The share of commit and push questions at work, two weeks after the release, counted apart. `permission_question.py` still lets a question about a commit pass, because the close has to ask.

## Back-out

Revert the commit.
