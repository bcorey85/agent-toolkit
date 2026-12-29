---
type: "Change"
change_type: "fixed"
title: "The only test that ties two copies of one fact is kept"
description: "The test reviewer no longer deletes the only test that holds two copies of one fact equal, such as a label map or a limit that a screen repeats from the server. The builder and the plan verifier get the same rule."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-28T23:04:01-06:00"}
seq: 35
origin: "user"
kind: "user-rule"
components: ["agent/test-reviewer", "skill/coder-core", "agent/plan-verifier"]
evidence: ["user rule", "seeded round"]
watches: []
asked: "2026-12-28: one fact in two places must be fixed, so the last check that keeps two copies equal must not go"
unmeasured: "Only the test-reviewer text was measured. The sentences in coder-core and plan-verifier, and the words cut from coder-core, have had no run."
queue: "1108"
---

## Change

- `skills/_shared/reviewer/packs/test.md`, Intent step 4: a test that is the only thing holding two copies of one fact equal is `KEEP` when the copies cannot be one, as across two languages or two systems. A test that only repeats a registry's or a constant's values is still a cull.
- `agents/plan-verifier.md`, Changed tests: such a test is never a cull.
- `skills/coder-core/SKILL.md`, Tests are yours: keep such a test. To stay at 1,421 words these went, each said elsewhere in the file or without effect of its own: "not implementation details", "Check your work", the example "a test whose case another covers", and a second "pins verbatim".

## Evidence

A review deleted four tests that compared a screen's labels and limits with the server's values, as minor culls. Drift there costs little (a readable "unknown" label, a refused entry that the form keeps), so the tests missed the bar for a likely, costly failure. But nothing else said when the two copies part.

## Result

`test-reviewer` alone, three runs a side, the old text against the new. On a small public tree with two such tests and two plain repeats of a constant, where drift costs little: the two tests were kept in 0 of 6 readings with the old text and in 6 of 6 with the new; both texts cull the plain repeats in 6 of 6. On a first tree where drift blocked a download, both texts kept the tests, so that one could not show it.

On a larger branch, five of the six tests that the old text culls in at least two of three runs are still culled, among them a copy of a constant. All culls together: 21 with the old text, 19 with the new.

## Watch

Nothing.

## Back-out

Revert the commit.
