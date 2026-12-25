---
type: "Change"
change_type: "changed"
title: "The close fixes four gaps in formatting, whole suites, credit and row writes"
description: "The close formats only what the repo formats, settles whole-suite plan commands, holds credit on an unmet criterion and writes a round's rows in one call."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-24T16:50:31-06:00"}
seq: 17
origin: "user"
kind: "user-rule"
components: ["skill/close-branch", "shared/review-loop"]
evidence: ["user-rule", "unproven"]
watches: []
asked: "2026-12-24: make the close of a branch cost less time and money with the same review quality"
unmeasured: "No full close has run on the new text; paid replays are still to come."
---

## Change

The fix pass runs a formatter only when the repo itself runs it. A whole-suite command is narrowed to the changed parts in every repo. Without CI nothing runs the whole suite, and the last message says so. `_shared/plan-format.md` says the same of a wide run that a plan lists in its Close pass. Credit also needs every criterion met. The review rows of a round go in one Bash call, each row's content unchanged. The close writes the rows before the credit: an escape is tied to the review runs logged before the credit, so with the old order every escape after a close was stored as found before it.

## Evidence

A second reading of the close cut.

## Result

The four places now say what was ruled.

## Watch

Format-only diffs and escape rows on branches closed this way.

## Back-out

Revert the commit that carries this note.
