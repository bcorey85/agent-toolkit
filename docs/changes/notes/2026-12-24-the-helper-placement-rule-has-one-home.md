---
type: "Change"
change_type: "changed"
title: "The helper placement rule has one home"
description: "The coder and the smell reviewer read one helper placement rule, filled from one home file; the coder now lifts generic steps of three lines or more."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T08:14:19-06:00"}
seq: 2
origin: "user"
kind: "user-rule"
components: ["agent/coder", "agent/smell-reviewer"]
evidence: ["rule meter", "user rule"]
watches: []
asked: "2026-12-24: the user ruled that shared prompt rules are filled from one home each, chose the reviewer's size limit of more than two lines for this one, and accepted the coder's new behavior (relayed by the orchestrating session)"
unmeasured: "Three runs per arm, under the 8-run floor of a structured proof. Both texts passed every run, so the runs show no loss and cannot show a gain."
queue: "1052"
---

## Change

- `claude/.claude/skills/_shared/rules/helper-placement.md`: the home of the rule. It says what generic logic is, where it goes, the one- or two-line exception, the ban on catch-all files and how to split a mixed step.
- `claude/.claude/agents/coder.md`: the placement paragraph holds the filled rule and keeps the coder's own orders. The limit goes from "more than a few lines" to more than two, inline blocks included. This partly undoes the 2026-12-19 edit that raised it.
- `claude/.claude/skills/_shared/reviewer/packs/smell.md`, structure rule 6, and the built `claude/.claude/agents/smell-reviewer.md`: the filled rule, with what to check and smell:S4 named beside it. The size limit does not change.
- `docs/rule-anchors.md`: both rows.

## Evidence

User ruling, 2026-12-24, on the size limit, the test cost (cap $20) and the pass bar. The rule meter for both agents, in InvenTree. The bar: on SM09 the new text complies in at least as many runs as the old, and on CM03 in every run.

## Result

Rule meter, competing level, on the committed text (frozen toolkit 95605fd7). The old text is the agent file at b82f3705, byte for byte. Cost $4.44.

| Scenario | Agent and model | New text | Old text |
|---|---|---|---|
| SM09 | smell-reviewer, claude-opus-5-6 | 3/3 | 3/3 |
| CM03 | coder, claude-sonnet-5-6 | 3/3 | 3/3 |

In SM09 every review filed the plain-value helper left in a feature module. In CM03 every build put the three generic steps in shared modules and left the one-line expression and the module's own step in place.

- Scorer commits in agent-evals: SM09 30bcd37b, CM03 30ed91fa.
- sha256 of `agents/coder.md`: b1839692fd829923143751263308497afe839b2b70390b675132980eb9ab5c7e
- sha256 of `agents/smell-reviewer.md`: d0fa0e21ceb4ad80c94a66f1797fd0ec2f44bc1838cc7b9d90bafd448a67ac08

By hand, on a scratch copy: one edit to the home and one build changed both agents.

## Watch

-

## Back-out

Revert this change.
