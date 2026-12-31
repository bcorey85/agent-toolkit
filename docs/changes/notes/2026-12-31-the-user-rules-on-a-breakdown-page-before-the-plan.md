---
type: "Change"
change_type: "added"
title: "The user rules on a breakdown page before the plan"
description: "Before a plan exists, the user edits one page with a home for each rule, value, list, message, state and name, and the build order. The plan, the build and the reviews are held to it."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-31T12:43:25-06:00"}
seq: 1
origin: "user"
kind: "user-rule"
components: ["skill/eng-spec", "skill/architect-core", "agent/architect", "skill/code", "agent/phase-look-reviewer", "agent/plan-reviewer", "agent/plan-verifier", "skill/close-branch", "shared/review-loop", "shared/plan-format", "script/phase-look", "agent/closest-piece-finder", "script/plan-check"]
evidence: ["user rule", "fresh readers", "procedure run"]
watches: []
proof: ["a session wrote the breakdown page of a real ticket from these texts, search included, 2026-12-31: 7 fixes, 8 new items, 5 build steps, 6 calls", "a session ran the look after a phase on a saved phase, 2026-12-31: 7 places found, 5 mended, 2 held"]
asked: "2026-12-31: build the page for use on the user's own app, what needs one home first in the order, a reader after each phase, no test that compares two sides. Later that day, on samples: headlines with short labelled lines and no table, a head, a search for what the code already has before the page is shown, references by headline, and no page that opens by itself"
unmeasured: "Whether fewer copies and second names are left at the end. The first ticket the user plans with it is the first reading. The look has run once in a real session, on a saved phase, and a session that mends by its last text has not run."
searched: {"by": "a search agent and a second Claude session, neither of which wrote the texts", "others": ["skills/eng-spec/SKILL.md joined: a change to the page the user ruled on is theirs, and the end message compares the page too", "skills/_shared/plan-format.md joined: a step of the page is never cut again for its size", "skills/_shared/review-loop.md joined: the coder that mends findings gets the page", "skills/close-branch/SKILL.md joined: a row can be held, and the rows are checked without criteria too", "skills/code/SKILL.md joined: a ruling during the build changes the page", "skills/eng-spec/phases/6b-review.md joined: both plan readers get the page, when there is one", "skills/adr/SKILL.md joined: the page is a source of the decision record", "skills/_shared/lane-brief.md stays: a lane asks nothing in its own pane, but the answer to the page comes there, as 5a-breakdown.md says", "agents/coder.md stays: its search for second versions holds without a page and for a coder that mends findings", "skills/coder-core/SKILL.md stays: follows the code against a plan, and the page is a ruling", "agents/smell-reviewer.md stays: copies in test code are its job at the close, since the look after a phase reads app code alone"]}
queue: "1151"
---

## Change

- **The page.** `eng-spec/phases/5a-breakdown.md`, new, runs after the talk. The architect writes `breakdown.md` by `architect-core` § Breakdown page: a head, the result, what to fix first, one home for each new thing, the build steps, and the calls that are the user's. Each thing is a headline with short labelled lines under it; the build steps name what they use by headline. The session says that the page is ready and which key opens it: nothing opens by itself, since that would clash with sessions side by side.
- **The search before it is shown.** A fresh `closest-piece-finder` gets each new item by what it does, without name or home, and answers with the closest code. The architect opens each piece: it does the job, so it is used, or `closest` says what it lacks. In the plan such a unit's Reuse Map line names the headline in place of a search of its own, and `plan_check.py` fails it when the page has no `closest` line there.
- **What it holds.** Every rule, fixed value, list, message and state that the ticket adds or touches, one line of code too, and every new name that another file will use. Where one home is not possible, the row says what stands in the way.
- **The order** starts with what needs one home. Older code on the page is work of the ticket, whatever its size: the limit of five files holds only for what the page does not order.
- **After each phase** `code/page-look.md` lays out the phase's app code (`scripts/code/phase_look.py`) for a fresh `phase-look-reviewer`. What stands twice is mended in the same session. What the builder holds to be wrong, or what would change a shown text or stored value that the ticket leaves alone, goes to the user in one line, unmended, and holds no tick. What the page lacks goes on the page and into the stop.
- **At the close** the reviewers of copies and names get the page as the user's ruling, `plan-verifier` checks each row, and the last message counts them.
- **The rule on repeats** keeps its place in `code/SKILL.md` § Tradeoff decisions as an exception in another line, not as a bullet of its own: `agents/coder.md` alone says when a repeat is moved or held.
- **Out:** the three rejected approaches (brief, plan and two steps), `## Refactor Candidates`, a whole plan written in Stage 1, the acceptance line for a large opening, the builder's own search for second versions when there is a page, and duplicates in `architect.md` and the plan template.

A small ticket without a page (GO-LEAN), a plan from before this change and a request without a plan get none of this: they keep the builder's own search. The look compares with HEAD, so it does not see a part of the phase that is committed before it.

Files: `claude/.claude/agents/architect.md`, `claude/.claude/agents/bug-reviewer.md`, `claude/.claude/agents/closest-piece-finder.md`, `claude/.claude/agents/coder.md`, `claude/.claude/agents/docs-reviewer.md`, `claude/.claude/agents/phase-look-reviewer.md`, `claude/.claude/agents/plan-reviewer.md`, `claude/.claude/agents/plan-verifier.md`, `claude/.claude/agents/smell-reviewer.md`, `claude/.claude/agents/test-reviewer.md`, `claude/.claude/skills/_shared/plan-format.md`, `claude/.claude/skills/_shared/review-loop.md`, `claude/.claude/skills/_shared/reviewer/core.md`, `claude/.claude/skills/_shared/rules/plan-is-a-guide.md`, `claude/.claude/skills/_shared/rules/repeat-reach.md`, `claude/.claude/skills/adr/SKILL.md`, `claude/.claude/skills/architect-core/SKILL.md`, `claude/.claude/skills/close-branch/SKILL.md`, `claude/.claude/skills/code/page-look.md`, `claude/.claude/skills/coder-core/SKILL.md`, `claude/.claude/skills/eng-spec/SKILL.md`, `claude/.claude/skills/eng-spec/phases/3-scope.md`, `claude/.claude/skills/eng-spec/phases/4-explore.md`, `claude/.claude/skills/eng-spec/phases/5a-breakdown.md`, `claude/.claude/skills/eng-spec/phases/5b-decisions.md`, `claude/.claude/skills/eng-spec/phases/6-finalize.md`, `claude/.claude/skills/eng-spec/phases/6b-review.md`, `claude/.claude/skills/eng-spec/phases/7-handoff.md`, `claude/.claude/skills/eng-spec/templates/spec-template.md`.

## Evidence

At work 13 of 22 leftover copies and names followed a line of the plan, which nobody but Claude had ruled on. None of the 26 build phases of four plans at home reshaped older code first.

The look comes from a trial of 2026-12-30: with a reader after each of two phases, 10 of the 15 rows that the user would send back were still left, 13 without. So the look alone does not end copies; the page has to.

## Result

One session on a real ticket wrote the page from these texts: 7 fixes, 8 new items, 5 build steps, 6 calls, no table. Price: 0.55 dollars and 1.8 minutes for the draft, 0.62 and 1.1 for the search, 0.20 and 0.6 to finish it.

The search, on that ticket, had to find three older pieces that readers had found by hand. Sonnet found all three at medium (0.87 dollars) and at low effort (0.50); Haiku missed one (0.11). In the run above the search dropped one new item, named closer pieces for four and added two calls. A run before it put the answer in a file that the architect could not open, so the agent now has to give all of it in its reply.

One value that the code has twice, once as a status and once as a reason shown to a person, was named by the search but not put under Fix first as a double. A rule was added that whatever stands in several places goes there. With it, worded in three ways, in four finishes of that page, other fixes grew to cover more places; this one stayed two things each time.

The look, on a saved phase of another app: 7 places that stood twice or away from their home, 5 mended, 1 left for the user, 1 above the limit of five files; none joined wrongly. The reader alone took 0.63 dollars and 1.6 minutes, the session 2.57 and 4.8. It put 39 rows on the page, one for each text; now things with the same home share a row.

## Watch

The first ticket planned with it: what the user changes on the page, their minutes, what a blind reading still finds twice, dollars, minutes.

## Back-out

Revert the commit.
