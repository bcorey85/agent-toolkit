---
type: "Change"
change_type: "changed"
title: "An ask that changes nothing no longer stops the close"
description: "A question whose answer changes no behavior, check or criterion waits for the last message, which also names how each open point of the phase stops ended."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T20:05:09-06:00"}
seq: 27
origin: "work-count"
kind: "user-rule"
asked: "2026-12-24: the user accepted that 2.0.0 ships this change without proof, and that work on the flow goes on after it"
components: ["skill/close-branch"]
evidence: ["user rule", "work log"]
watches: []
unmeasured: "No run has used the new text yet."
---

## Change

- `skills/close-branch/SKILL.md`: an ask whose answer changes no behavior, check or criterion never stops the close. The placeholder stays and the ask goes in the last message.
- A question that a phase stop already asked is not asked again before the last message. What the user decides (access, dependencies, ticket changes, scope, protected files) still stops the close.
- The last message names what happened to each open point of a phase stop, and what showed a wrong one wrong.
- A problem that breaks a criterion ends as a fix, as disproved, or as an ask that names the criterion, whoever found it. That the old code did the same is no reason to leave it. The criteria recheck gets every open item, and a criterion that one breaks is not met.
- Reasons and repeated lines in the same file are gone.

## Evidence

In one full run on Actual, the close stopped before its final checks to ask for a username in a release note, which the last phase stop had asked already. In the same run the reviewers disproved an open point, and no message said so.

In a full run on an app the toolkit had never seen, the close found that old code breaks a criterion, wrote "as before, listed for the user", and reported every criterion as met.

## Result

Words stay level. No new record and no script.

## Watch

-

## Back-out

Revert the commit.
