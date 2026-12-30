---
type: "Change"
change_type: "changed"
title: "A worktree session is a main session, lanes only in agent-evals"
description: "Outside agent-evals, a session in a new ticket worktree is a main session: it asks the user itself and reports to nobody."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-30T13:46:13-06:00"}
seq: 9
origin: "user"
kind: "user-rule"
components: []
evidence: ["user rule", "judgment"]
watches: []
asked: "2026-12-28: new ticket work gets its own worktree without an ask, small edits stay on the branch, and only agent-evals uses lanes; 2026-12-30: yes to the wording and to landing once the meter run passes, passed on by the lead session"
unmeasured: "The rule meter has not run on the new sentences; it runs before they land, together with those of the note on one word for an AC."
searched: {"by": "a Claude session that did not write the texts", "others": ["skills/close-branch/SKILL.md stays: says what a lane does beside what a user close does, and a main session is a user close", "skills/_shared/plan-format.md stays: who runs a check of its own, whoever the session is", "skills/hillclimb/SKILL.md stays: lists the lanes a session started, for reading only"]}
queue: "1125"
---

## Change

- `claude/.claude/orchestration.md` § Git: new ticket work outside agent-evals starts in its own worktree with no ask, a small edit stays on the current branch, and a session in such a worktree is a main session that starts no skill the user did not request, except `/code` for a build. The session that opened it tells the user its name and to go on there. Lane rules hold only in agent-evals and when a session splits its own task.
- `claude/.claude/CLAUDE.md` § Safety Rails: points at that section before ticket work or a worktree, and says that only a reporting lane sends user commands to another session.
- `claude/.claude/skills/_shared/lane-brief.md`: a session that reports to nobody stops reading there.
- `claude/.claude/skills/code/SKILL.md`, `claude/.claude/skills/eng-spec/phases/5-interview.md` and `claude/.claude/skills/eng-spec/phases/7-handoff.md`: only a reporting lane sends asks on.
- `claude/.claude/skills/peer-review/SKILL.md`: its throwaway worktree is exempt from the worktree rules.
- `pi/.pi/agent/AGENTS.md`: new, one line that points Pi at the same section.

## Evidence

The old rule made every new worktree inside herdr a lane: it reported to the session that started it, could not ask the user, and ran a skill the user had not asked for. Seen twice, on 2026-12-28 and 2026-12-29.

## Result

The user talks to the new session directly. The rule has one home, and every other text points to it.

## Watch

-

## Back-out

Revert the commit.
