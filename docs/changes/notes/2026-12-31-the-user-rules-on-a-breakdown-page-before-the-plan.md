---
type: "Change"
change_type: "added"
title: "The user rules on a breakdown page before the plan"
description: "Before a plan exists, the user edits one page with a home for each rule, value, list, message, state and name, and the build order. The plan, the build and the reviews are held to it."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-31T12:43:25-06:00"}
seq: 1
origin: "user"
kind: "user-rule"
components: ["skill/eng-spec", "skill/architect-core", "agent/architect", "skill/code", "agent/phase-look-reviewer", "agent/plan-reviewer", "agent/plan-verifier", "skill/close-branch", "shared/review-loop", "shared/plan-format", "script/phase-look", "script/open-page"]
evidence: ["user rule", "fresh readers", "procedure run"]
watches: []
asked: "2026-12-31: build the page for use on the user's own app, what needs one home first in the order, the page opens by itself, a reader after each phase, no test that compares two sides"
unmeasured: "Whether fewer copies and second names are left at the end. The first ticket the user plans with it is the first reading. The look after a phase and the opening of the page have run against stand-ins only, never in a real session."
searched: {"by": "a search agent and a second Claude session, neither of which wrote the texts", "others": ["skills/eng-spec/SKILL.md joined: a change to the page the user ruled on is theirs, and the end message compares the page too", "skills/_shared/plan-format.md joined: a step of the page is never cut again for its size", "skills/_shared/review-loop.md joined: the coder that mends findings gets the page", "skills/close-branch/SKILL.md joined: a row can be held, and the rows are checked without criteria too", "skills/code/SKILL.md joined: a ruling during the build changes the page", "skills/eng-spec/phases/6b-review.md joined: both plan readers get the page, when there is one", "skills/adr/SKILL.md joined: the page is a source of the decision record", "skills/_shared/lane-brief.md stays: a lane asks nothing in its own pane, but the answer to the page comes there, as 5a-breakdown.md says", "agents/coder.md stays: its search for second versions holds without a page and for a coder that mends findings", "skills/coder-core/SKILL.md stays: follows the code against a plan, and the page is a ruling", "agents/smell-reviewer.md stays: copies in test code are its job at the close, since the look after a phase reads app code alone"]}
queue: "1151"
---

## Change

- **The page.** `eng-spec/phases/5a-breakdown.md`, new, runs after the talk. The architect writes `breakdown.md` by `architect-core` § Breakdown page: when it is done, one home each, the order, and up to three choices with the reason against each. `scripts/tools/open_page.py` opens it in herdr's annotate view; comments or an approval come back as the next message.
- **What it holds.** Every rule, fixed value, list, message and state that the ticket adds or touches, one line of code too, and every new name that another file will use. Where one home is not possible, the row says what stands in the way.
- **The order** starts with what needs one home. Older code on the page is work of the ticket, whatever its size: the limit of five files holds only for what the page does not order.
- **After each phase** `code/page-look.md` lays out the phase's app code (`scripts/code/phase_look.py`) for a fresh `phase-look-reviewer`. What stands twice is mended in the same session. What the builder holds to be wrong, or what would change a shown text or stored value that the ticket leaves alone, goes to the user in one line, unmended, and holds no tick. What the page lacks goes on the page and into the stop.
- **At the close** the reviewers of copies and names get the page as the user's ruling, `plan-verifier` checks each row, and the last message counts them.
- **The rule on repeats** keeps its place in `code/SKILL.md` § Tradeoff decisions as an exception in another line, not as a bullet of its own: `agents/coder.md` alone says when a repeat is moved or held.
- **Out:** the three rejected approaches (brief, plan and two steps), `## Refactor Candidates`, a whole plan written in Stage 1, the acceptance line for a large opening, the builder's own search for second versions when there is a page, and duplicates in `architect.md` and the plan template.

A small ticket without a page (GO-LEAN), a plan from before this change and a request without a plan get none of this: they keep the builder's own search. The look compares with HEAD, so it does not see a part of the phase that is committed before it.

## Evidence

At work 13 of 22 leftover copies and names followed a line of the plan, which nobody but Claude had ruled on. None of the 26 build phases of four plans at home reshaped older code first.

The look comes from a trial of 2026-12-30: with a reader after each of two phases, 10 of the 15 rows that the user would send back were still left, 13 without. So the look alone does not end copies; the page has to.

## Result

One page written from these texts by a fresh session, on a real ticket: 45 lines, 12 rows, 8 steps, 0.49 dollars and 1.1 minutes after a brief of 1.65 dollars and 2.5 minutes. The look cost about 1.59 dollars and 2 minutes a phase in the trial, in a somewhat longer form.

## Watch

The first ticket planned with it: what the user changes on the page, their minutes, what a blind reading still finds twice, dollars, minutes.

## Back-out

Revert the commit.
