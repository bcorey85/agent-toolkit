---
type: "Change"
change_type: "changed"
title: "In round 1 a second reader checks a plan for dead code and copied rules"
description: "The checks for dead code and for rules written twice move from the plan reviewer to a second agent that reads the finished plan for these two only. In its test it missed the bar by one find, 27 of 35 where 28 were asked."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T11:09:41-06:00"}
seq: 24
origin: "bench"
kind: "user-rule"
components: ["skill/eng-spec", "agent/plan-reviewer"]
evidence: ["bench run", "user rule"]
watches: []
asked: "2026-12-25: the user asked whether more faults can be caught in the plan before the build, with quality and speed ahead of cost"
unmeasured: "The bar of its own test was missed by one find. One run on each of six plans; no build was made from its finds. How many finds a real plan gets is not known."
---

## Change

- `phases/6b-review.md` step 19c: in the same message as round 1's `plan-reviewer` dispatches, planning sends one `general-purpose` agent. It gets the whole plan, the ticket and the criteria, for every plan and never a shard.
- `templates/dead-code-and-copies.md` is its whole job: **dead code the plan orders** (what a phase keeps or stops calling, and nothing in the running product uses at the end) and **a rule the plan has written twice** (a second copy that would have to change with the first).
- Its report is saved as `review-round1-dead-code-and-copies.md`. Its GAPs are settled like the plan reviewer's. A round is clean only when every reader says so.
- `agents/plan-reviewer.md` loses the two checks, which it had since 2.3.0 ([change](2026-12-25-the-plan-reviewer-looks-for-dead-code-and-doubled.md)), and gets back the clause on something built here that the codebase already does.
- To stay inside the word limit of the planning texts, `phases/6b-review.md` says some steps in fewer words. The report on what each repair created is gone.

## Evidence

bench run: the prompt as shipped ran once on each of six real plans that had already been reviewed twice by the plan reviewer alone and twice by the plan reviewer with the two checks inside its text.

user rule: on 2026-12-25 the user put quality and speed before cost, asked for more to be caught in the plan, and, after the test and a second judge's check, ruled that the reader goes in.

## Result

**The bar was missed, and the miss stands.** It asked for 28 of the 35 true finds that the two checks had made inside the plan reviewer's text. The second reader named 27.

- Of the 26 finds worth a planner's time it named 21. One review with the checks inside names 30.5 of the 35 on average.
- None of its 44 claims was ruled false, 6 were partly true.
- It also made 9 finds worth fixing that no earlier review of the same plan had. A second reader, of another vendor and blind, upheld 7 of the 9: 1 as filed, 6 with a part of the claim wrong. The other 2 it ruled not worth a fix.
- 0.42 dollars a plan. The second reader ran on Sonnet, as it does when planning sends it. The reviews it is compared with ran on Opus.
- Minutes, corrected: from its first step on it is faster than the plan reviewer on each of the four plans where both can be read that way (1.0 against 2.2, 1.1 against about 4.6, 1.5 against 2.6, 1.7 against about 4.4). The first count took the whole life of an agent, with the wait before its first step, which was 0 to 3.9 minutes depending on the round. That made it look slower on two plans.
- Why the checks are not in the plan reviewer's own text: over the six plans, 3 of the 8 finds of other kinds that both of its reviews make with today's text are in neither review with the checks added, one of them a blocker. A second blind reader, working from the reviews alone, listed the same three. It also listed one find in the other direction that the first count had missed, so the loss is likely, not proven.
- What such finds are worth was shown with the checks inside: three plans repaired by them gave half the structure faults in the finished code (13.0 to 6.0 over three apps, two builds a plan).

## Watch

-

## Back-out

Revert the commit.
