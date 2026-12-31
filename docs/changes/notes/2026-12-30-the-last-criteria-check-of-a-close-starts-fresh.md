---
type: "Change"
change_type: "changed"
title: "The last criteria check of a close starts fresh and no longer waits for the app's own timers"
description: "After the fixes the close sends a new plan-verifier with the verdicts so far and the fix diff, in place of waking the first one. An item that waits on a timer of the app is checked with that timer at seconds."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-30T13:57:00-06:00"}
seq: 8
origin: "session-report"
kind: "fix"
components: ["skill/close-branch", "agent/plan-verifier"]
evidence: ["home evidence", "code read"]
watches: []
asked: "2026-12-30: the lead session of agent-evals asked for one change to the close, to be tried in one pair of closes before it lands. The user approved the smaller version, without the split of the quality list, on 2026-12-30 at 15:16"
searched: {"by": "the session that wrote the change, and again the lead session, which did not write it, with rg over the rule texts for plan-verifier, recheck, fix.diff and Manual Verification", "others": ["skills/_shared/review-loop.md stays: it does not send the plan-verifier"]}
unmeasured: "One whole close an app, against closes recorded on an older text, so no price is settled. Those closes also ran with a split of the quality list that is not in this change. Whether the timer sentence brings the short wait about was not seen. The rule meter did not run on the lines that went."
---

## Change

- `claude/.claude/skills/close-branch/SKILL.md`, Step 5: a fresh `plan-verifier` gets the Step 2 prompt, the verdicts with their evidence, the fix diff and what is open. Step 2 keeps the evidence in `<state>` in place of the agent's id.
- `claude/.claude/agents/plan-verifier.md`: on a `recheck` it reads the fix diff first and verdicts only what the prompt names, the tests the fix changed and each verdict the fix breaks.
- `claude/.claude/agents/plan-verifier.md`: for an item that waits on a timer of the app, it starts the app from a script outside the repo with that timer at seconds. The app's own job must fire, and the real value is read in the code.
- Repeats that went to stay under the word limit: the table under "Your scope" and the line "Not plan judgment" in `plan-verifier.md`. The opening, "Ticket ACs", "Every item" and "Write scope" say the same.

Left as they are: `skills/review/log-review-finding`, whose row for the second review already keeps the tree after the fixes as a commit for 90 days, and the opencode copy of the plan-verifier in dotfiles, since no close runs there.

## Evidence

- **Fresh recheck.** On four recorded closes of two apps, run again after their fixes, no verdict changed. It costs 0.40 dollars less a close as the mean, 0.19 to 0.77. One run each.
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

**The two closes ran with one more change, which was dropped.** It split the items of `quality-read.md` over three reviewers. It had no number in its favour: 24 of 24 planted faults found with it and without it, and no finding of its own in four reviews. It also gave the bug-reviewer dead weight, which that agent's own text hands to the smell-reviewer. So the smell-reviewer keeps the whole list as before, and no whole close ran on exactly the texts of this change.

## Watch

Nothing.

## Back-out

Revert the commit.
