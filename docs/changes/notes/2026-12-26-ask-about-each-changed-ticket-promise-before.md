---
type: "Change"
change_type: "fixed"
title: "Ask about each changed ticket promise before handoff"
description: "Planning asks about each changed promise in the final plan, even if a planner had ticked the decision as a choice to show."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-26T00:10:09-06:00"}
seq: 1
origin: "session-report"
kind: "procedure-rule"
components: ["skill/eng-spec"]
evidence: ["session report", "manual handoff"]
watches: []
test: ""
proof: ["Step 18 manual walk: five proposed changes, including two under one scope decision and a ticked show, produced five separately numbered questions in 20 rows. The queue numbers matched all five changes."]
unmeasured: "A manual walk, not a run of a planning agent. Neither the final plan check nor the word counts establish that a planner will recognize a change or send every question."
---

## Change

Phase 7 compares the ticket and the user's stated intent with the final plan before choosing what to ask. It corrects the Summary and opens a decision for each changed promise without a specific user ruling, even after a repair. The four-choice limit still applies to choices the planner owns. It no longer decides which changes the user sees.

Each proposed change gets its own number and before-and-after row, including changes inside a scope warning. A lane relays the questions. An earlier answer naming that exact change stands. The handoff lists the approved changes.

## Evidence

A plan changed five ticket lines. The message named only four changes or their effects. The other decision was marked for display, which allowed it to become a topic reference instead of a question. A longer display list would still have treated a recommendation as permission.

## Result

In a manual walk, a proposal to drop mobile export appeared as a question even with four display choices ahead of it. Approving two numbered changes and rejecting a third left the two unanswered changes open. Neither a general go-ahead nor a scope decision supplied those answers.

## Watch

A planner can still overlook a difference between the promise and the proposed result, especially if the criterion repeats the ticket verbatim.

## Back-out

Restore the previous Phase 7 text and its matching anchor.
