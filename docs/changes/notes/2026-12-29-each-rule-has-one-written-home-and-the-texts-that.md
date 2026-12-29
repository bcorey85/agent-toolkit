---
type: "Change"
change_type: "changed"
title: "Each rule has one written home, and the texts that contradicted each other are joined"
description: "A rule that stood by hand in several texts now stands once in skills/_shared/rules/, or in the text that owns it, and the other places are filled from it or point to it. Where two texts gave different orders, one of them is gone."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-29T08:20:27-06:00"}
seq: 4
origin: "user"
kind: "user-rule"
components: ["agent/coder", "agent/smell-reviewer", "agent/test-reviewer", "agent/code-reviewer", "agent/plan-verifier", "skill/code", "skill/close-branch", "skill/eng-spec", "skill/refactor", "shared/review-loop", "shared/lane-brief"]
evidence: ["user rule", "judgment"]
watches: []
asked: "2026-12-29: the user asked that each toolkit rule gets one written home, after three rules were found drifted or in conflict in one morning"
unmeasured: "No session has run on the new texts and the rule meter did not run. Each changed order below is a ruling, not a result."
queue: "1111"
---

## Change

**Who decides** (`skills/_shared/rules/who-rules.md`, new; fills `skills/code/SKILL.md`; the review loop, `/close-branch` and `/refactor` read it)
- The user decides a change to a ticket criterion that `CLAUDE.md` leaves to the user, access that no criterion settles, a dependency, protected text, and what is costly to undo. The session settles the rest, open product behavior included, and shows it. Before, the loop and the close sent every product choice to the user.
- A correct finding is never rejected. Before, the review loop could reject one for a choice it could defend.
- `/refactor` settles a reviewer's question by the same rule. Before, each went to the user.
- A user's answer that another session relays counts once that session has recorded it in the repo. Planning took a relayed answer as it came.
- Planning keeps its own list of what it asks and what it only shows. "You decide" from the user never covers a line that needs its own yes, such as a new package.
- A defect that stands only in code the branch has no part in stays untouched and goes into the report. Before, a contained one was fixed. A defect in code that the branch changes, or that its new code calls, is fixed as before.

**Ticket criteria** (`CLAUDE.md` § Ticket Acceptance Criteria is the home)
- Planning, its handoff, the close and `plan-verifier` follow it: an orchestrating session rules only on criteria that a session wrote, and a reword that lets no other result pass needs no sign-off.

**Copies** (`copies.md` new text, `repeat-reach.md` new)
- A repeat of any size is a copy until someone names a change that must reach one place and not the other. The builder moves every place when that takes 5 files or fewer, and asks once above that. `/refactor` and `complexity-reviewer` no longer send a move to the user only because it crosses modules.
- A pure calculation of one or two lines, used once, stays in the component.

**Tests** (`required-tests.md`, `cull.md`)
- The builder no longer deletes an older test that repeats another. It leaves none in its own diff.
- A failure that ships a defect unseen counts as costly, as it does for the reviewers.
- Gone: the advice to turn like tests into a table, the example that flags a security fix without a test, and "no mocks" for a criterion's test. An outside service is answered at the HTTP boundary.

**Reviewers**
- The code reviewer asks when a change puts a new private record or field behind an opening that was already there. Before, it only noted it.
- `test-reviewer` calls a value that only the plan backs `plan-backed`, not proven, and a value that breaks the ticket a bug also when the plan agrees. It reports an empty check on a must-fix path without a criterion, reads uncommitted tests, and gives a cull that a mutation must decide one grade: an `ask` at must-fix.
- A reviewer stops and reports after a blocked read of a credential, as `CLAUDE.md` says.
- `plan-verifier` names a bug it notices in one line. The docs and structure reviewers name the owner of a finding outside their duty by the core's rule only.
- The core and the calibration file no longer say that the review loop runs the full check at the end. It never does.
- `reviewer-calibration.md` points to the core for the premise check and the dispositions in place of its own version. Its two readers, `complexity-reviewer` and the opencode code reviewer, now also look for every other site of a defect they find.

**Lanes, commits and the rest**
- A lane stops for the user after each phase, except on the toolkit and on agent-evals. It may fix a repeat outside its brief's files by the repeat rule, and edit the scripts' `CLAUDE.md` on the orchestrating session's go-ahead. A blocked hook step no longer stops a lane that has an approved path. CI runs the whole suite, and the last message says when nobody did.
- `/debug` adds one check, where the bad value came in, not one per layer.
- `/glossary` takes the glossary's word, then the code's most used word, before the ticket's.
- `/commit` pushes a worktree's branch too.
- `/hillclimb` and the escape follow-up put a judgment miss in the planner's or the builder's text first. A rule for a reviewer comes last.
- `/test-audit` logs its finding rows as `refactor-rows.md` says, all in one call.

## Evidence

One session read every live text and listed 48 pairs that give different orders for one input. A second reader, without sight of that list, found 18. Seven of those are on both lists and match eight of the 48. The orchestrating session ruled on each pair joined here.

The wider copy rule was tried on four phases, without the other changes here, and left no fewer faults than v2.22.0 in a small blind reading. It ships because the user ruled it, not because of a measured gain.

## Result

Not measured. The agents, skills and rules, `CLAUDE.md`, `display.md` and `orchestration.md` together go from 89,413 to 89,019 words.

## Watch

-

## Back-out

Revert the commit.
