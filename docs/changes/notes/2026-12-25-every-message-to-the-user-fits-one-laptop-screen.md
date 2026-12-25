---
type: "Change"
change_type: "changed"
title: "Every message to the user fits one laptop screen"
description: "At most 30 terminal lines, about 200 words. The rest goes in a file that the message names; asks, failures and uncertain points keep their line."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T11:16:00-06:00"}
seq: 13
origin: "user"
kind: "user-rule"
components: ["shared/display", "skill/eng-spec", "skill/code", "skill/close-branch", "shared/walk"]
evidence: ["user rule"]
watches: []
asked: "2026-12-25: the user asked that any reply from the toolkit fit the height of a normal laptop screen where possible, because scrolling up to read and answer on every turn is tiring"
unmeasured: "The rule meter did not run, and no planning, phase or close message has been written under this text yet."
---

## Change

- `display.md` gets `## One Screen`: at most 30 lines as the terminal shows them, about 200 words, with what needs an answer last.
- What does not fit goes in a file that the message names. Every ask, failure and uncertain point keeps a line in the message, so nothing that needs the user is hidden in a file.
- `/eng-spec`: the opening names at most three finds and numbers the ways. The last message has a read-back of 6 lines in place of 15, and 4 decisions to check in place of 7. More than two open approvals get a line each, with their blocks in the decision log.
- `/code`: the full stop text is in `stop.md`, and the reply is its one-screen form. A walk stop that hunk did not take goes in full in `stop.md`, no longer in the reply.
- `/close-branch`: the full report is in the close's state file. The last message counts what is settled and names what is open, failed, not reviewed or about to be deleted.

## Evidence

user rule: see `asked`. Three planning openings written just before this change had 374, 379 and 382 words.

## Result

-

## Watch

-

## Back-out

Revert the commit.
