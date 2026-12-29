---
type: "Change"
change_type: "changed"
title: "Each input gets one order: the last conflicts and second words of the rule texts"
description: "The conflicts, drifts and second words that a third blind search still found between the rule texts are settled: each input gets one order, and the statement that disagreed is gone or names its exception."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-29T15:24:59-06:00"}
seq: 13
origin: "session-report"
kind: "user-rule"
components: ["agent/coder", "agent/code-reviewer", "agent/smell-reviewer", "agent/test-reviewer", "agent/docs-reviewer", "agent/domain-language-reviewer", "agent/plan-verifier", "agent/plan-reviewer", "agent/complexity-reviewer", "agent/architect", "skill/code", "skill/close-branch", "skill/eng-spec", "skill/refactor", "skill/review", "skill/review-findings", "skill/review-run", "skill/peer-review", "skill/pr-comments", "skill/cc", "skill/stage", "skill/triage", "skill/hillclimb", "skill/reflect", "skill/glossary", "shared/review-loop"]
evidence: ["user rule", "judgment"]
watches: []
asked: "2026-12-29: the user asked that each toolkit rule gets one written home, after three rules were found drifted or in conflict in one morning, and approved the lines in CLAUDE.md and orchestration.md"
unmeasured: "No session has run on the new texts and the rule meter did not run. Each changed order below is a ruling, not a result."
searched: {"by": "three free helpers that did not write the texts", "others": ["skills/eng-spec/phases/1-ticket.md joined: another order of places to take the ticket from", "skills/_shared/review-loop.md joined: it still ordered a fix at every site", "skills/close-branch/SKILL.md joined: its own words for how a finding is graded", "skills/_shared/reviewer/packs/test.md joined: the report form still asked for the ledger in every scope", "skills/_shared/reviewer/packs/code.md joined: a second budget for nits", "agents/plan-reviewer.md joined: the coder as the reader of a plan", "skills/eng-spec/templates/spec-template.md joined: the closing row now points to its one home", "skills/refactor/SKILL.md joined: an accepted ask reached no list, and the script still sent nits", "skills/_shared/lane-brief.md joined: how a user's answer is recorded now stands in orchestration.md", "skills/_shared/reviewer-calibration.md stays: it is read by the complexity reviewer alone, which has no core", "skills/test-audit/SKILL.md joined: what its branch scope runs and which findings it sends on; its order for a mutation stays, since it can start the run", "agents/complexity-reviewer.md joined: its own words for where a repo's rules stand", "agents/spec-questions.md joined: two example questions still held two sentences", "display.md stays: the stage report names itself as the longer message", "skills/_shared/rules/helper-placement.md stays: repeat-reach names the exception to it"]}
queue: "1111"
---

## Change

**Orders that a normal session meets**
- Old code with the same defect that the branch has no part in is reported, not fixed. The builder's core now says so, and the close and the fix packet point to it: a fix still reaches every other site inside the branch.
- What a plan's handoff lists under **Check these** is ruled, the glossary words on their shared line too. The handoff marks those choices in the decision log, so the builder and the reviewers can see it. A choice named only by topic stays the planner's, and nobody asks about it.
- `/refactor` keeps nits out of the work list and names them in the report; an ask that the session accepts goes in. It says that a coder builds there in place of `/code`.
- `/reflect` does not count a repeat that the build had to move as work out of scope.
- `/pr-comments` says where its run folder is. The asks of a close carry the marks of `display.md`.

**Rarer inputs**
- A failing check that the plan declares red until a later phase is no ordering fault. A lane never runs the whole suite, even when the plan orders it. A held repeat above 5 files holds no tick and gets no new helper.
- A review finding that is right but would undo a ruling is asked, not skipped as wrong.
- The test reviewer runs all four intent steps on a diff, asks for the cull ledger only where that step ran, and files an assertion against derived intent alone as an ask. The loop and the close reject an ask that only a mutation run can settle, unless one ran.
- `/triage` takes the ticket of the argument first, then the thread's, then the branch's. A bug with no known cause goes to `/debug` before any other route.
- A lane's last report says whether its close is done.
- `/triage` and `/eng-spec` take the ticket from the same places in the same order.

**Scripts**
- `/stage` reads the removed lines of an index file too. A file that loses real code, or an import that only runs code, goes to the human instead of being staged unread.
- The size in the run row of a branch audit counts uncommitted and untracked lines, as the finder reads them.

**One home, one word**
- New in `skills/_shared/rules/`: how a finding is graded, where a repo's own rules stand, what to do with a stop, how listed user rulings are read, what becomes of an ask that waits for a mutation run. Each fills two to four texts.
- The reviewers' core alone holds the level of an ask and the rule on cached diagnostics.
- AC, builder, coder packet, collapse, review loop and orchestrating session replace their second words.

**Lines the user approved on 2026-12-29**
- `CLAUDE.md`: whoever owns an AC rules on a cut of it. A session-written queue item with the `hitl` label is the user's. A sign-off may stand in any `## Plan Deviations` line.
- `orchestration.md`: a session records a user's ruling in the other session's repo before it passes the ruling on. Long output of a `/code` or close run goes to the run folder.

## Evidence

Three free helpers searched the texts blind; a judge read both places of each of 171 rows and held 54 as real. Of these, 50 are repaired in the texts here, two by the lines the user approved, and one by the change of the same day on how a review starts. One waits for the user: a heredoc or a chain that a skill orders after `EnterWorktree`.

## Result

`/stage` staged an index file that lost a constant before the change, and queues it for reading after. The other rows are texts that no session has run.

## Watch

-

## Back-out

Revert the commit.
