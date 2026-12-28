---
type: "Change"
change_type: "changed"
title: "Planning asks only in the talk and at the end"
description: "/eng-spec asks for a permission in the Phase 5 talk or in Phase 7, and no progress message between them names an ask."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-27T19:40:00-06:00"}
seq: 7
origin: "session-report"
kind: "fix"
components: ["skill/eng-spec"]
evidence: ["census"]
watches: []
asked: "The user asked for approvals once, at the end of planning"
unmeasured: "No run with the new line. The cause was read from saved sessions."
---

## Change

- `claude/.claude/skills/eng-spec/SKILL.md`, **Who rules**: a point that is the user's is asked in the Phase 5 talk or in Phase 7, never between, and no progress message names one.
- To stay in the word budget, two sentences around it and one in `phases/5b-decisions.md` are shorter. Their rules are the same.

## Evidence

census: two readers went through three planning talks of real tickets. Of 18 asks, 7 repeated one that was still open, 4 of them about one test package. The first ask stood in a progress message, while the plan reviews ran. Each review that came back brought Claude Code's own reminder to "end by asking again" for any decision still open, and three of the repeats followed one directly. With no ask before the reviews are in, there is nothing to repeat.

## Result

Not measured. The next plans show it.

## Watch

In the next plans: does a message between the talk and the handoff name an ask?

## Back-out

Revert the commit.
