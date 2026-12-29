---
type: "Change"
change_type: "changed"
title: "The last small doubles and second words in the toolkit's texts are settled"
description: "The last 59 places where two toolkit texts ordered different things or used two words for one thing, all of low harm or none. None is left out for its size."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-29T13:32:57-06:00"}
seq: 9
origin: "user"
kind: "user-rule"
components: ["agent/coder", "agent/code-reviewer", "agent/smell-reviewer", "agent/test-reviewer", "agent/docs-reviewer", "agent/domain-language-reviewer", "agent/complexity-reviewer", "agent/mutation-tester", "agent/spec-leak-check", "skill/code", "skill/close-branch", "skill/eng-spec", "skill/refactor", "skill/review-findings", "skill/peer-review", "skill/hillclimb", "skill/test-audit", "skill/glossary", "skill/triage", "skill/escape", "skill/list", "skill/drive", "skill/adr", "shared/review-loop"]
evidence: ["user rule", "judgment"]
watches: []
asked: "2026-12-29: the user asked why not every rule found twice was fixed; every row a second search found is now fixed, small ones too"
unmeasured: "No session has run on the new texts and the rule meter did not run. Each changed order is a ruling, not a result."
queue: "1111"
---

## Change

**Orders that contradicted each other**
- A new private field behind an old opening is a `fix` when an AC or the user already says who may see it.
- A log row after `EnterWorktree` goes in a call of its own, with no heredoc. The planning commit is two calls there.
- `+fast` reaches every reviewer and coder of a run. `/triage` no longer sends it to `/code`, which has no such modifier.
- The test reviewer has a verdict for a rare test with no survivor. It names three strengths of backing, `plan-backed` among them. `CULL-COVERED` belongs to `cull-all` only. Its report form shows a hygiene `fix`.
- After a failed label check the nit limit is that of the reviewer's pack.
- `/peer-review` may make its temporary worktree without asking. Its text no longer says that nothing leaves the terminal: it saves a note and a log row.
- `/hillclimb` queues at most seven and counts the rest.
- A reviewer's ask goes to whoever may rule it, not always to a person.
- The close shows each ask in one row, leaves the verifier's lines in the plan alone, asks for the happy-path test on a ticketless branch too, and keeps the reviewer's name on a deferred finding.
- A merge of two versions that would change an AC is a `PLAN-IMPACT`.
- A defect that a PR comment reports counts as reported, a bot's comment too, by each route.
- One word for two meanings is no finding when each meaning stays in its own area.
- `/drive` calls `nvim-jump` with the note it needs. `/glossary` finds only files named `glossary.md`, as the review loop does.
- A queue item that a session wrote has owner `session`, with or without a ticket file, unless it has the `hitl` label. The second rule for it is gone.

**Second homes taken out**
- The frontend rules point to the helper rule for a small calculation. The lines on early returns and on splitting a component stand in the global `CLAUDE.md` only.
- The class of a logged finding is the one the finding carries.

**One word for one thing**
- AC, not ticket criterion or acceptance sentence. Change note, not change file. Run folder, not scratch folder. Ask, not question, where the user rules. Dispatch, not launch or spawn. Duty, not lens, for what a reviewer checks. Phase 6b, not 6.5. Composable or hook, not state unit. A surviving mutant is no longer a survivor: that is the test that stays. `/list` says what an item needs, not its gate. Rulings in this loop are no longer called standing. Rework is one kind of waste. A lane is a worktree with a brief.
- The names of scripts, hooks, keys and the plan's "Success Criteria" stay.

Two lines in `orchestration.md` go to the user as proposals.

## Evidence

The rows and their verdicts come from a judge that wrote none of the texts. The same judge checks each row against this change. No gate gets looser.

## Result

Not measured. The agents, skills and rules, `CLAUDE.md`, `display.md` and `orchestration.md` together stand at 88700 words.

## Watch

-

## Back-out

Revert the commits.
