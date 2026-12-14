---
type: "Change"
change_type: "changed"
title: "Reviewers give no level and check their own labels before handing back"
description: "check-labels derives each finding's level from its rule ID, reviewers get the classes and rule-ID source in their prompt and run the check themselves, and the main session gets the exact call."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-13T19:55:42-06:00"}
seq: 13
origin: "bench"
kind: "procedure-rule"
components: ["script/review-row-vocab", "agent/review-loop"]
evidence: ["bench", "procedure run"]
watches: []
proof: ["2026-12-13: ran check-labels --finding fix core:M3 bug --finding ask code:S1 smell from the branch: exit 0, printed fix must-fix core:M3 bug and ask should-fix code:S1 smell; core:M9 exited 1 with the undefined rule ID error."]
queue: "603"
---

## Change

`claude/.claude/scripts/lib/review_row_vocab.py` `check-labels --finding SEVERITY RULE_ID CLASS` takes no level. It derives the level from the rule (`defined_rule_level`) and, on success, prints one `<severity> <level> <rule_id> <class>` line per finding. `claude/.claude/skills/_shared/review-loop.md` Step 3's prompt tail lists the classes, says where valid rule IDs come from (the `- ` lines of severity-core.md and the reviewer's pack), states which rule levels a Fix and a Nit take, and has each reviewer run check-labels on its own findings before handing back. Step 4 gives the exact call, forbids `--help`, and takes each finding's level from the printed line. `claude/.claude/agents/docs-reviewer.md` and `domain-language-reviewer.md`, whose Bash was limited to git and rg, now also allow that check-labels command.

## Evidence

Bench, 50 standalone /review round-1 runs at an older pin: the main session ran check-labels 402 times and `--help` 283 times, and asked reviewers for relabeled reports 115 times in 48 of 50 runs. The top errors were a level that disagreed with the rule ID (19) and an undefined rule ID (9). The level is a function of the rule ID.

## Result

Procedure run only. See the queue item for the five-tree smoke that counts relabel messages and `--help` calls in the main session.

## Watch

-

## Back-out

Revert the script and Steps 3 and 4 together: the loop's call form and the script's arguments must match.
