---
type: "Change"
change_type: "changed"
title: "Smell-reviewer greps for existing code each added inline block re-implements"
description: "The smell-reviewer gets a reuse-search step: for each inline block the diff adds, it greps the block's file and sibling modules for an existing helper, schema, constant or closure that does the same job, and reports a re-implementation as smell:S2 naming it."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-14T16:56:04-06:00"}
seq: 3
origin: "bench"
kind: "fix"
components: ["agent/smell-reviewer"]
evidence: ["bench"]
watches: []
test: ""
queue: "656"
asked: "2026-12-14T17:15:00-06:00: The user approved shipping the reuse step over finding 2026-12-14-smell-reviewer-yield-changes-the-fitted-reuse-step's HOLD (52 vs 51 should-fix+, within noise at k = 1)."
---

## Change

`claude/.claude/agents/smell-reviewer.md` gains one paragraph after **Bounded by the dispatch**: **Reuse search, before you write the
report.** For each block the diff adds inline (a regex, a check, a constant table, a parse or format step, a closure),
the reviewer greps the block's own file and its sibling modules by literal, field names and verb. A block that
re-implements existing code is a smell:S2 finding naming that code's `file:line`. The text is the benched arm's, word
for word.

## Evidence

Finding `2026-12-14-smell-reviewer-yield-changes-the-fitted-reuse-step` (#656): on #640's 50 trees, the shipped
reviewer against the same reviewer plus this paragraph, one blind grader per tree.

## Result

52 against 51 should-fix-or-higher labels, at $0.414 against $0.408 per such finding, with 0 against 1 false labels on
the controls. The step caught two re-implemented helpers that every review seat had missed (#12 and #14); the shipped
reviewer caught neither.

## Watch

None opened. The bench ran k = 1 per tree, and the two should-fix-or-higher totals are within noise. The verdict rests on the named targets (#12, #14) and the controls.

## Back-out

Delete the **Reuse search, before you write the report.** paragraph from `claude/.claude/agents/smell-reviewer.md`.
