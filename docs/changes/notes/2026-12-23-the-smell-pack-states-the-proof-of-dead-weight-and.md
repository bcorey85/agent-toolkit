---
type: "Change"
change_type: "changed"
title: "The smell pack states the proof of dead weight and the copy bar once"
description: "The smell pack states what proves dead weight only in smell:S3, and logic repeated in a diff counts only when smell:S1 or smell:S2 fits."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-23T18:13:55-06:00"}
seq: 11
origin: "user"
kind: "user-rule"
components: ["agent/smell-reviewer"]
evidence: ["user rule"]
watches: []
asked: "2026-12-23: the user asked to fix both violations that /reflect found in the smell pack"
queue: "1036"
---

## Change

- `claude/.claude/skills/_shared/reviewer/packs/smell.md`, Evidence paragraph: a dead-weight claim carries the proof smell:S3 names for its shape. Before, it asked for a reference count for every dead-code claim, while the rule itself also accepted a contract line or a cited changed line.
- Structure rule 4: it keeps the reference search and the defensive scaffolding shapes, and points to smell:S3 for what counts as a use and what to cite. Before, it counted a test as a consumer, which the rule does not. The reasons a guard cannot fire (the callee, the type, upstream validation) are now places to look, not proof.
- Structure rule 1: the same logic twice in a diff is a finding only when smell:S1 or smell:S2 fits. Before, any repeat was one, while the reuse search said that two agreeing sites fit neither rule.
- Anti-churn: smell:S1 and smell:S2 decide which copies must stay in sync. Before, it set its own bar: any copy whose drift would change the output, at any size.
- `claude/.claude/agents/smell-reviewer.md` is rebuilt from the pack.

## Evidence

/reflect violations 2a5543143d8f46af and bb6ff29cd36b4c46: one rule stated in several places with different terms.

## Result

Rule meter, claude-opus-5-6, with the rule, on the built agent with sha256 35fcc4fc, before the Anti-churn edit and while copies and unused code were must-fix:

| Scenario | Reviews that pass | Pass means |
|---|---|---|
| SM06 | 3 of 3 | all four unused pieces filed as must-fix, no control filed |
| SM05 | 3 of 3 | all four copies filed as must-fix with every site cited, the control not filed |

The final text, with every later change on this branch, was run again: the counts are in the note on the smell findings.

Limits: three reviews each, and no runs without the rule; the baselines are the earlier SM05 and SM06 rounds. SM05 is a small app. The SM05 control is one value at two agreeing sites. One SM06 piece is a `None` check that cannot fire.

## Watch

-

## Back-out

Revert this change and rebuild the agent with `build_reviewers.py`.
