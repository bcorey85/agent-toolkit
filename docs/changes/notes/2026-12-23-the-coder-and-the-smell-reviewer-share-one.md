---
type: "Change"
change_type: "changed"
title: "The coder and the smell reviewer share one definition of a copy"
description: "What counts as a copy is one marked passage in the smell pack, and build_reviewers.py writes it into the coder too; --check fails when either differs."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-23T22:57:42-06:00"}
seq: 18
origin: "user"
kind: "user-rule"
components: ["agent/coder", "agent/smell-reviewer", "skill/code"]
evidence: ["rule meter", "user request"]
watches: []
asked: "2026-12-23: the user approved one home for the definition of a copy, shared by the coder and the reviewer, on condition that the coder's own copies rule passed its test, which it did"
unmeasured: "The rule meter ran three coder builds and three reviews a scenario, under the 8-run floor of a structured proof. The search exception in the code skill has no run."
queue: "1029"
---

## Change

- `claude/.claude/skills/_shared/reviewer/packs/smell.md`, smell:S1: the definition of a copy is one passage between `copies` markers. The rule ID, level and evidence stay outside it.
- The definition: a decision or fact of any size at two or more sites, or a repeated block of 8 lines or more. It is a copy only when one change of the fact would need a separate hand edit at each site. A test's expected value, generated output and frozen history are not sites.
- `claude/.claude/scripts/tools/build_reviewers.py` writes the passage into `claude/.claude/agents/coder.md`, and `--check` covers that file.
- `claude/.claude/agents/coder.md`: the passage replaces the coder's own sentence on lookalikes and expected values. The rest of the file is unchanged.
- `claude/.claude/skills/code/SKILL.md`: the coder prompt that bans exploring with search commands now allows the check of the diff for copies before hand-back.

## Evidence

User request, 2026-12-23. The rule meter for both halves. The user approved up to $20 for the whole test, the three coder builds included, on 2026-12-23 at 22:37:07 -06:00 (relayed by the orchestrating session). It cost $14.29, of which EX02 $2.92.

## Result

By hand, on a scratch copy: a hand edit to the passage in either built agent makes `--check` exit 1, and one edit to the passage in the pack changes both built agents.

Rule meter, claude-opus-5-6, the smell-reviewer built with the shared passage (commit c5242a79): SM07, which holds two agreeing copies, 3 of 3 reviews with all five defects filed; SM06, 3 of 3.

Rule meter, scenario EX02, the coder on the shipped text (sha256 e6a4de98), three builds, all COMPLIED:

| Coder text | Second copies left |
|---|---|
| shared definition | 0 of 12 chances |
| the old wording | 1 of 12 |
| no rule | 10 of 12 |

The look-alike pair stayed apart, the old tests hold and the ticket's jobs work in all three builds. The rows for the old wording and for no rule are from the earlier EX02 round. 0 against 1 of 12 shows no loss, not a gain.

## Watch

-

## Back-out

Revert this change. Put the last sentence of the coder's hand-back check back by hand.
