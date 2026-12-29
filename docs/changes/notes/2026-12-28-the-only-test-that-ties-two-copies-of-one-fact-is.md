---
type: "Change"
change_type: "fixed"
title: "The only test that ties two copies of one fact is kept"
description: "The test reviewer no longer deletes the only test that holds two copies of one fact equal, such as a label map or a limit that a screen repeats from the server."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-28T23:04:01-06:00"}
seq: 35
origin: "session-report"
kind: "structured"
proof: ["2026-12-28-told-to-keep-the-only-test-that-ties-two-copies-of"]
components: ["agent/test-reviewer"]
evidence: ["seeded round"]
watches: []
unmeasured: "Measured on one small branch and one guard branch, with planted tests. Real branches will show whether a test is kept as a tie although its two copies could be one."
queue: "1108"
---

## Change

- `claude/.claude/skills/_shared/reviewer/packs/test.md`, Intent step 4, built into `claude/.claude/agents/test-reviewer.md`: a test that is the only thing holding two copies of one fact equal is `KEEP` when the copies cannot be one, as across two languages or two systems. A test that only repeats a registry's or a constant's values is still a cull.

## Evidence

A review deleted four tests that compared a screen's labels and limits with the server's values, as minor culls. Drift there costs little (a readable "unknown" label, a refused entry that the form keeps), so the tests missed the bar for a likely, costly failure. But nothing else said when the two copies part.

## Result

`test-reviewer` alone, eight runs a side, the old text against the new, by hand and not in the rule meter. On a small public tree with two such tests and two plain repeats of a constant, where drift costs little:

- The two tests were kept in 0 of 16 readings without the rule and in 16 of 16 with the rule.
- Both texts cull the plain repeats in 16 of 16.
- The first three runs a side (0 of 6 against 6 of 6) were seen before the mark for all eight was set. The next five (0 of 10 against 10 of 10) came after it.

On a first tree where drift blocked a download, both texts kept the tests, so that one could not show it.

On a larger branch, three runs a side, five of the six tests that the old text culls in at least two of three runs are still culled, among them a copy of a constant. All culls together: 21 with the old text, 19 with the new.

## Watch

Nothing.

## Back-out

Revert the commit.
