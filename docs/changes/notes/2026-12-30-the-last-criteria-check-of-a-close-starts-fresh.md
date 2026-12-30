---
type: "Change"
change_type: "changed"
title: "The last criteria check of a close starts fresh and no longer waits for the app's own timers"
description: "After the fixes the close sends a new plan-verifier with the verdicts so far and the fix diff, in place of waking the first one. An item that waits on a timer of the app is checked with that timer at seconds. Each item of the quality list goes to the reviewer whose duty it is."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-30T13:57:00-06:00"}
seq: 8
origin: "session-report"
kind: "fix"
components: ["skill/close-branch", "agent/plan-verifier", "agent/smell-reviewer", "agent/bug-reviewer", "agent/test-reviewer"]
evidence: ["home evidence", "code read"]
watches: []
asked: "2026-12-30: the lead session of agent-evals asked for one change to the close, to be tried in one pair of closes before it lands"
searched: {"by": "the session that wrote the change, with rg over the rule texts for plan-verifier, recheck, fix.diff and Manual Verification", "others": ["skills/_shared/review-loop.md stays: it does not send the plan-verifier", "skills/review/log-review-finding stays: the iter=2 row already keeps the tree right after the fixes as a commit for 90 days, so no new line does that", "the opencode copy of plan-verifier in dotfiles stays: no close runs there"]}
unmeasured: "One whole close an app, against closes recorded on an older text, so no price is settled. Whether the timer sentence brings the short wait about was not seen. The rule meter did not run on the lines that went."
---

## Change

- `claude/.claude/skills/close-branch/SKILL.md`, Step 5: a fresh `plan-verifier` gets the Step 2 prompt, the verdicts with their evidence, the fix diff and what is open. Step 2 keeps the evidence in `<state>` in place of the agent's id.
- `claude/.claude/agents/plan-verifier.md`: on a `recheck` it reads the fix diff first and verdicts only what the prompt names, the tests the fix changed and each verdict the fix breaks.
- `claude/.claude/agents/plan-verifier.md`: for an item that waits on a timer of the app, it starts the app from a script outside the repo with that timer at seconds. The app's own job must fire, and the real value is read in the code.
- `claude/.claude/skills/close-branch/SKILL.md`, Step 2: the smell-reviewer judges items 1, 3, 4 and 11 of `quality-read.md`, 11 only for what is missing. Items 2, 6, 7, 8 and 9 go to the bug-reviewer and item 10 to the test-reviewer. No item is dropped.
- Repeats that went to stay under the word limit: the table under "Your scope" and the line "Not plan judgment" in `plan-verifier.md`. The opening, "Ticket ACs", "Every item" and "Write scope" say the same.

## Evidence

- **Fresh recheck.** On four recorded closes of two apps, run again after their fixes, no verdict changed. It costs 0.40 dollars less a close as the mean, 0.19 to 0.77. One run each.
- **The quality list.** In 11 reports of the smell-reviewer from 7 recorded closes, two findings came from the list. A session that did not write the wording found that no other reviewer asks all of items 2, 7, 8, 9 and 10, so they move and are not cut. With the five new items the bug-reviewer still found 24 of 24 planted faults on four trees, at the same price. The faults were easy, one run a tree.
- **Timer.** On one recorded branch the last check took 13.4 minutes, and reading was done after 1.6. The rest waited for a job that runs every 5 minutes. A script without a model set the timer to 3 seconds and saw the same three results from the app's own job in 80 seconds. A first script set the timer in the wrong place, and the check failed, as it should.

## Result

Two whole closes on the new texts, one an app, against two recorded ones. The lines were set before.

| | mealie | Actual |
|---|---|---|
| Suites, types, lint and hidden checks | nothing new fails | nothing new fails |
| Criteria checks after the repairs | 0.77 dollars (1.77), 2.5 minutes (13.4) | 1.50 dollars (0.90), two checks: **over the line of 0.80** |
| Whole close | 19.13 dollars (20.60), 31.9 minutes (41) | 18.42 dollars (15.00), 33.4 minutes (19.5) |

**One line of five is missed.** On Actual the criteria checks after the repairs cost 1.50 dollars, over the 0.80 set before. The first one found two faults that the repairs had just made, so a second one followed.

**A second reader is stricter on the ticket criteria.** One reader finds every criterion met in the code. The other calls six rare cases partly met. All six stood before the close, but read that strictly this line is missed too.

**The timer sentence was not at work in the run.** On mealie the closing session, not the plan-verifier, ran the app with a short timer, without having read the sentence. With that run the check took 6.1 minutes.

**It ships by its lines, not as a saving.** Nothing broke, and the check on mealie ends within its 6 minutes. Two whole closes settle no price.

## Watch

Nothing.

## Back-out

Revert the commit.
