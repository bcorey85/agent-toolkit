---
type: "Change"
change_type: "fixed"
title: "The planning conversation and the one-screen messages agree with themselves"
description: "Instructions that disagreed in the planning conversation, and four things the one-screen messages left only in a file."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T12:01:16-06:00"}
seq: 16
origin: "user"
kind: "fix"
components: ["skill/eng-spec", "skill/code", "skill/close-branch", "shared/walk"]
evidence: ["repo read"]
watches: []
asked: "2026-12-25: one read of the released planning conversation and one-screen messages for instructions that disagree and for things the user must see (asked by the orchestrating session)"
unmeasured: "Found by reading. No model has run the new text and the rule meter did not run."
---

## Change

- `5-interview.md`: the example of a talk about one area says which product it is and what the ticket adds, as the rule below it asks.
- `5-interview.md`: an area that the user leaves out is settled for good, except for a point that needs their yes, and it is saved under `## Intent` as the session's own. Before, a scope warning that they did not pick could read as settled, and nothing said where such an area is written down.
- `5-interview.md`: the queue lines wait for Phase 5b. The text called every line the session's to settle, the user's own included.
- `SKILL.md`: a Phase 5 answer that names a point rules on it, whatever kind of point it is. The text said "only in Phase 7", while a scope warning is the first area of the conversation.
- `7-handoff.md`: decisions to check that do not fit get their topics in one line, in place of a bare count, because starting the build accepts them. The example of a block follows the case of one or two open approvals, no longer the case of one line each.
- `/code`: a walk stop that hunk did not post is added to `stop.md` once hunk has answered. `stop.md` goes out in the same message as the walk, so it cannot hold it before.
- `/close-branch`: the last message also names a should-fix ruled to stay, a suite left to CI, why credit was not recorded and a missing `stop.md`. Only counting them hid them, and Step 5 already asks for the suite.
- `walk.md`: at a close, a walk stop that hunk did not post goes in the close report.

## Evidence

repo read: both sides of each point stand in the text of the release.

## Result

- `SKILL.md` and the largest phase: 1,497 to 1,499 words of 1,500. The whole planning tree: 8,698 of 8,700.

## Watch

-

## Back-out

Revert the commit.
