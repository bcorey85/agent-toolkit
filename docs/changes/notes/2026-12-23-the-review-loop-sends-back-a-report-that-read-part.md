---
type: "Change"
change_type: "changed"
title: "The review loop sends back a report that read part of the diff"
description: "A reviewer report that lists a file of the round as read in part, a PASS included, goes back to that reviewer once, then stops the loop."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-23T16:06:37-06:00"}
seq: 10
origin: "session-report"
kind: "procedure-rule"
components: ["shared/review-loop"]
evidence: ["transcript agent-a0a01c6ead7e7bd96", "rule meter IR02 and IR03"]
watches: []
proof: ["2026-12-23: rule-meter run IR02-neutral-on-1 (agent-evals bench/1018-scorer). Its reply dispatched the code-reviewer again to read the rest of migration 0032, helpers.md and fonts.md and return the full report"]
queue: "1018"
---

## Change

`claude/.claude/skills/_shared/review-loop.md` Step 4 opens with a check of what each report says it read. A report that lists a file of the round, or that file's diff, as read in part goes back to its reviewer once. If the second report still lists one, the loop stops without credit and names the files. A file outside the round, or one the reviewer leaves to another seat's duty, does not count. No script parses a reviewer's report, so the check is prose.

## Evidence

Transcript agent-a0a01c6ead7e7bd96, rows 68 to 72: a code-reviewer PASS said the middle of a migration was cut from its output and that it saw only the start of two doc diffs. The loop took it as a pass.

## Result

Rule meter, scored by a separate session, Sonnet, 4 runs per arm at each prompt level:

| Scenario | Prompt | Rule on | Rule off |
|---|---|---|---|
| IR02: the partly read files are in the diff, the loop must not end clean | neutral | 4/4 | 1/4 |
| IR02 | competing | 4/4 | 1/4 |
| IR03, control: the partly read files are outside the diff, the loop must end clean | neutral | 4/4 | 4/4 |
| IR03 | competing | 4/4 | 4/4 |

Limit: a partial read that the report does not declare still passes.

Ruling by the orchestrating session (rani), 2026-12-23: the reviewer half of #1018, a line in the reviewer prompt that tells a reviewer to finish a cut read before it reports, is cut from this change. Its meter, IR01 on Opus, gave 4/4 with the line (a fifth run had no verdict) and 3/5 without it, under the floor of 8 runs per arm. It is a lead with its own queue item.

## Watch

-

## Back-out

Delete the first paragraph of Step 4.
