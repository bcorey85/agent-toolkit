---
type: "Change"
change_type: "fixed"
title: "Ask about each changed ticket promise before handoff"
description: "Planning compares the promised results with the final plan and puts every change the user must rule on into one numbered question."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-26T00:10:09-06:00"}
seq: 1
origin: "session-report"
kind: "procedure-rule"
components: ["skill/eng-spec"]
evidence: ["session report", "manual handoff"]
watches: []
test: ""
proof: ["Step 18 manual walk: five changed promises, including two under one scope warning and one ticked show, produced one question with five numbered rows. The unchanged plan kept the same four-line message."]
unmeasured: "No planning agent was run. Neither the final plan check nor the word counts establish that a planner will recognize every change, ask the right person or send the whole question."
---

## Change

Phase 7 compares the final results against the ticket and the user's stated intent, including after repairs. A changed promise without its owner's dated ruling gets an open decision even if the planner had ticked it as a choice to show. The four-choice display limit applies only to choices the planner owns.

For changed criteria, follow `plan_check.py owner` and the ticket approval rule. The orchestrating session rules where allowed, including on session-written criteria. A lane does not grant itself permission. The user's own requests still bind. Record who ruled and when.

The user gets one question with a numbered before-and-after row for each change that needs their answer. The handoff lists approved changes. With no changes, add nothing.

## Evidence

A plan changed five ticket lines. The message named only four changes or their effects. The other decision was marked for display, which allowed it to become a topic reference instead of a question. A longer display list would still have treated a recommendation as permission.

## Result

In a manual walk the fifth row proposed desktop export instead of desktop and mobile. “1–4 yes, 5 no” settled four changes and required restoring mobile export. It did not settle the separate scope warning. A session-written criterion went to the orchestrator instead of adding a user question.

## Watch

A planner can still overlook a different result behind a criterion that repeats the original wording.

## Back-out

Restore the previous Who rules, Phase 5b and Phase 7 text and their matching anchors.
