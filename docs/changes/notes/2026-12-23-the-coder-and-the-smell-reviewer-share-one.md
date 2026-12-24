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
unmeasured: "The coder's new text has no result yet: its EX02 builds are still to run. The search exception in the code skill has no run."
queue: "1029"
---

## Change

- `claude/.claude/skills/_shared/reviewer/packs/smell.md`, smell:S1: the definition of a copy is one passage between `copies` markers. The rule ID, level and evidence stay outside it.
- The definition: a decision or fact of any size at two or more sites, or a repeated block of 8 lines or more. It is a copy only when one change of the fact would need a separate hand edit at each site. A test's expected value, generated output and frozen history are not sites.
- `claude/.claude/scripts/tools/build_reviewers.py` writes the passage into `claude/.claude/agents/coder.md`, and `--check` covers that file.
- `claude/.claude/agents/coder.md`: the passage replaces the coder's own sentence on lookalikes and expected values. The rest of the file is unchanged.
- `claude/.claude/skills/code/SKILL.md`: the coder prompt that bans exploring with search commands now allows the check of the diff for copies before hand-back.

## Evidence

User request, 2026-12-23. The rule meter for the reviewer half.

## Result

By hand, on a scratch copy: a hand edit to the passage in either built agent makes `--check` exit 1, and one edit to the passage in the pack changes both built agents.

Rule meter, claude-opus-5-6, the smell-reviewer built with the shared passage (commit c5242a79): SM07, which holds two agreeing copies, 3 of 3 reviews with all five defects filed; SM06, 3 of 3.

The coder half, EX02, has not run.

## Watch

-

## Back-out

Revert this change. Put the last sentence of the coder's hand-back check back by hand.
