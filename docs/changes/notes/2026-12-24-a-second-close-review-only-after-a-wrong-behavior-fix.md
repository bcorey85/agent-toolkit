---
type: "Change"
change_type: "changed"
title: "The close reviews a second time only after a wrong-behavior fix"
description: "Round 2 goes out when the fixes include a security, correctness or bug finding, or a file is still unread. It is one code-reviewer over the whole branch, or over only the unread files when only they call for it."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T20:15:21-06:00"}
seq: 28
origin: "work-count"
kind: "user-rule"
asked: "2026-12-24: the user accepted that 2.0.0 ships this change without proof, and that work on the flow goes on after it"
components: ["skill/close-branch"]
evidence: ["user rule", "work log"]
watches: []
unmeasured: "No run has used the new text yet."
---

## Change

- `skills/close-branch/SKILL.md`: round 2 runs only when the fixes include a security, correctness or bug finding, or a file is still unread. The session judges the finding itself.
- Round 2 is one fresh `code-reviewer` over the whole branch. When only unread files call for it, it reads those. The structure and docs reviewers have no round 2.
- Fixes made for a criterion in Step 5 follow the same rule when round 2 has not run.
- The last message names the fixes that no reviewer read.

## Evidence

Eight closes on two apps. On mealie round 1 fixed wrong behavior in 4 of 4, and round 2 then found at least one serious fault each time. On Actual it fixed none in 4 of 4, and round 2 found nothing serious or medium. The structure and docs reviewers found only small things in round 2. The eight closes share two tickets and six builds, so the rule and the app cannot be told apart.

## Result

A close without a wrong-behavior fix saves about 2 USD. Never more than two rounds, as before. No new record and no script.

## Watch

-

## Back-out

Revert the commit.
