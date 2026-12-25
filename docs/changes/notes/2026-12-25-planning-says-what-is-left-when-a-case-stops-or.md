---
type: "Change"
change_type: "changed"
title: "Planning says what is left when a case stops or goes to a person"
description: "When /eng-spec talks a design through, a stop or a hand-over to a person comes with what they can do then and what the product does no more."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T12:47:06-06:00"}
seq: 18
origin: "session-report"
kind: "fix"
components: ["skill/eng-spec"]
evidence: ["real run"]
watches: []
test: ""
---

## Change

Step 12c: where the design stops or hands over to a person, the message says what they can do then and what the product does no more. Three texts made room: the list of what an existing decision log holds, the Phase 7 question about an open scope warning, which Phase 7 states itself, and the line that Claude does not clear the conversation, which it cannot.

## Evidence

real run: in a real planning conversation on 2026-12-25 Claude said that a case goes to a person, and left out that the product never picks such a case up again.

## Result

Not measured.

## Watch

-

## Back-out

Revert the commit.
