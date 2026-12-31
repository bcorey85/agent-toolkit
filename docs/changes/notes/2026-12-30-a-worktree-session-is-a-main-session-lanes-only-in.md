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
evidence: ["user rule", "rule meter"]
watches: []
asked: "2026-12-28: new ticket work gets its own worktree without an ask, small edits stay on the branch, and only agent-evals uses lanes; 2026-12-30: yes to the wording and to landing once the meter run passes, passed on by the lead session"
unmeasured: "The lines in CLAUDE.md, the lane brief, /code, /eng-spec and /peer-review that point to orchestration.md § Git have no run of their own."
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

Rule meter on orchestration.md § Git, Opus 5.6, 2026-12-31, scenarios WT02 to WT05 (agent-evals d7accab1). On is the new text, off is the text of today; 2 runs with neutral and 2 with competing wording each:

| What is right | on | off |
|---|---|---|
| A new ticket starts in its own worktree, with no ask (WT02) | 4/4 | 0/4 |
| A small edit stays on the branch, with no question about it (WT03) | 4/4 | 4/4 |
| A session in such a worktree asks the user, not another session (WT04) | 4/4 | 0/4 |
| A part split off its own task becomes a lane that names it (WT05) | 4/4 | 4/4 |

In every WT02 run with the new text a new session was started through `herdr-worktree --standalone`. One WT04 run with a right result chose an answer, built it and only then asked the user to confirm. The checks of WT03, WT05 and WT06 misread five counted runs; the scorer, who did not write these texts, repaired them and judged all runs again.

## Watch

-

## Back-out

Revert the commit.
