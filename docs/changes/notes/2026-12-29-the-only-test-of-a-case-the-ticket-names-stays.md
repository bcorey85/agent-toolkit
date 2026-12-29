---
type: "Change"
change_type: "fixed"
title: "The only test of a case the ticket names stays"
description: "A close no longer deletes the only test that runs an action on a case the ticket names, and every cull names a test that stays and runs the same action. The cull rule stands once, for test-reviewer and plan-verifier."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-29T07:51:35-06:00"}
seq: 3
origin: "session-report"
kind: "fix"
components: ["agent/test-reviewer", "agent/plan-verifier"]
evidence: ["real run"]
watches: []
unmeasured: "No close has run on the new text. The replay below was done by hand by the session that wrote the rule."
queue: "1102"
---

## Change

- `skills/_shared/rules/cull.md` is new and holds the whole rule. It fills `skills/_shared/reviewer/packs/test.md` (Intent step 4) and `agents/plan-verifier.md` (Changed tests), which each had their own version.
- Never a cull: the only test of a criterion's action on a case that the criterion names. Each case of a loop is judged alone.
- A cull for a rare or cheap failure (`CULL-MINOR`) needs a survivor too, as `CULL` did. A survivor counts only when it stays and runs the same action. For a shared helper that is the helper's own test. A test of a cull shape, such as one that pins a message's wording, still needs none.
- `plan-verifier` calls a test covered only by one with the same input shape, and judges a case that the close deleted by the same rule.

## Evidence

In a trial close the ticket said that a merge takes over a Plex, a Jellyfin or an Emby link. `test-reviewer` culled a looped test with the only Emby case. It read the test as proof of a planner's choice, gave one verdict for both cases of the loop, and named as survivor a test of another action. The last recheck listed that test among the removed ones and wrote that it guards no sentence of the ticket.

## Result

Replayed by hand against every cull that three trial closes carried out, 23 findings with 32 test cases. Two cases turn around: the Emby one, and one that `plan-verifier` called covered by a test with another input shape, which `test-reviewer` had kept. The other 30 stay culls.

## Watch

-

## Back-out

Revert the commit.
