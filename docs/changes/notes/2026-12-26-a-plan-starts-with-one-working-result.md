---
type: "Change"
change_type: "changed"
title: "A plan starts with one working result"
description: "Plans start with the simplest working result. The builder marks safe cases left for later, cleans up and stops for the reader. Close settles the remaining cases."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-26T13:29:39-06:00"}
seq: 3
origin: "user"
kind: "user-rule"
components: ["skill/eng-spec", "agent/architect", "agent/plan-reviewer", "skill/code", "skill/close-branch"]
evidence: ["user rule", "home evidence"]
watches: []
asked: "2026-12-26: the user wants to read a working success before later variants, see what is not handled yet at its decision, and review the cleaned change before further work"
unmeasured: "Draft for a real ticket. The effect on comprehension and later edits is unknown. Neither a paid comparison nor the rule meter ran."
---

## Change

- A new plan starts with the happy path, not a shared contracts commit. Keep the first real caller and the protections against harmful outcomes. Group later cases by the decision they change. Existing numbered plans stay readable.
- Count preparation with the first result. Aim for about 200 feature lines in a sitting. Recut an opening majority; if the work cannot safely split, show the estimate and why in the acceptance lines.
- Leave one plain comment at each safe gap and show the remaining added comments at review. Where the repository forbids them, the stop alone names the gaps. Clean up and check again before the stop. Resolve the gaps in code and docs before close.

## Evidence

User rule. Two public plans were recut by hand. Both retained their final requirements. A direct account operation and a single successful webhook were useful first results, but even those needed real safeguards at the first write.

## Result

The planning format and both examples agree on the opening. The existing status parser remains unchanged. The reviewer no longer treats a dependency supplied by the same phase as missing. These are checks of the draft, not a measured improvement in review.

## Watch

On the next branch, could the reader follow the first result to its proof without a later commit? What did they have to read again after approving it?

## Back-out

Restore the prior phase guidance, stop and close rules and regenerate reviewers. Existing plans retain their numbered phases.
