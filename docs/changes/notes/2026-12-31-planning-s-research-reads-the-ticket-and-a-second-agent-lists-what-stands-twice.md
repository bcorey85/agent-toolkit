---
type: "Change"
change_type: "changed"
title: "Planning's research reads the ticket, and a second agent lists what stands twice"
description: "Two agents get the ticket by path, side by side: one maps the code it will touch, one lists what stands twice there. The question writer, the leak check, their two scripts and the exploration map are gone."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-31T16:33:30-06:00"}
seq: 5
origin: "user"
kind: "user-rule"
components: ["skill/eng-spec", "agent/spec-research", "agent/doubles-finder", "agent/spec-questions", "agent/spec-leak-check", "skill/architect-core", "script/goal-blind-research", "script/questions-check"]
evidence: ["user rule", "paired runs"]
watches: []
proof: ["two tickets of two apps, two runs a side, scored blind against a list made by hand and sealed before the runs, 2026-12-31: 113 of the list named by the two agents over four runs, 14 by the old chain"]
asked: "2026-12-31: research reads the ticket and lists what stands twice today, with several searches that each have one job; the question writer, the leak check and the exploration map go. After the first ticket's score the user ruled that the two agents ship when the second shows the same, with both missed marks told"
unmeasured: "Whether the page, the plan and the finished code hold fewer copies. No session has run the new phase 2 from its text: the runs sent the agents by script. How the architect works through a list of 30 to 50 entries has not been seen."
searched: {"by": "rg over agents, skills, scripts, tests, README and docs for the deleted names, for goal-blind and for the questions file, and one fresh review of the diff", "others": ["agents/copy-reviewer.md stays: the new agent reads its definition of twice there", "agents/domain-language-reviewer.md stays: the same for a clash of names", "agents/closest-piece-finder.md stays: it searches for what the page adds, later, from a list and not from the ticket", "agents/phase-look-reviewer.md stays: it reads a finished phase"]}
queue: "1152"
---

## Change

- **`spec-research`** gets the path of the ticket, not a list of questions. It writes the same map: at most 800 words, facts with file and line, no opinion, each line opened again before it is written. Where the ticket says something the code does not bear out, it writes what the code says. What stands twice is no longer its job.
- **`doubles-finder`**, new, gets the same path at the same time. Its only job: what stands twice in the code that the ticket will touch, each rule buried inside something that a second caller will need, and each clash of names. It has no definition of twice or of a clash of its own: it reads those of `copy-reviewer.md` and `domain-language-reviewer.md`, as the look after a phase does. It answers in its reply, whole.
- **Phase 2 of `/eng-spec`** sends both with one call each and puts the second answer under `# Stands twice` in `02-research.md`.
- **The architect** goes through that list for the breakdown page: a line on this ticket's path gets one home, every other one is listed at the page's end.
- **Out:** the agents `spec-questions` and `spec-leak-check`, `goal_blind_research.py`, `questions_check.py`, their tests, `01-questions.md`, the exploration map, and the count of questions in the log line of a planning run.

A plan folder that already holds `01-questions.md` finishes as before: the names stay in the list of plan files. `spec_surfaces.py` reads the list along with the map: it looks up more names and passes over most. A view or handler on the list that writes rows has to be named in a phase or under what the plan leaves alone, as one on the map had to before. The four lists of the test added 9 to 22 names each, and none of them was a view by its name.

Files: `claude/.claude/agents/spec-research.md`, `claude/.claude/agents/doubles-finder.md`, `claude/.claude/agents/spec-questions.md`, `claude/.claude/agents/spec-leak-check.md`, `claude/.claude/skills/architect-core/SKILL.md`, `claude/.claude/skills/eng-spec/SKILL.md`, `claude/.claude/skills/eng-spec/phases/1-ticket.md`, `claude/.claude/skills/eng-spec/phases/2-research.md`, `claude/.claude/skills/eng-spec/phases/4-explore.md`, `claude/.claude/skills/eng-spec/phases/7-handoff.md`, `claude/.claude/skills/eng-spec/templates/spec-template.md`.

## Evidence

Research without sight of the ticket was a safeguard that no round had ever tested. Its price was a script with three agents one after the other, and a map that cannot look for what this ticket will touch.

## Result

Two tickets of two apps, two runs a side, Sonnet everywhere. A fresh Opus reader listed by hand what stands twice, is buried or has two words, before any run. Another scored all answers without knowing the side, and checked every claim against the code. Over the four runs of each side:

| | Old chain | One agent, map and list | Two agents |
| --- | --- | --- | --- |
| Named, of 226 | 14 | 53 | 113 |
| Wrong entries | 7 | 2 | 5 |
| Dollars a ticket | 1.36 | 0.92 | 1.65 |
| Minutes a ticket | 3.3 | 2.4 | 2.1 |

Two runs of the one agent together name 21 and 14 of the two lists, one run of the two agents 38 and 18.5. So it is the second job that helps, not a second try.

**Two marks set before the runs were missed.** The two agents were to cost no more than the old chain: they cost about a fifth more. And no needed place that both old runs name was to be lost: one was, in both runs, how approval checks the name of a template; a second one was named in one run of two. The agents were not reworded for it, since that would fit them to that ticket. The user ruled on both on 2026-12-31.

## Watch

The next tickets planned with it: how many lines of the list go on the page, how many are named as staying, and whether a blind reading of the finished code still finds one that the list had.

## Back-out

Revert the commit.
