---
type: "Change"
change_type: "fixed"
title: "Stop leaves a choice between fixes to the user"
description: "A question offering two fixes can reach the user even when it opens like a request for permission."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-14T22:46:02-06:00"}
seq: 5
origin: "work-count"
kind: "fix"
components: ["script/turn-end-gate", "script/permission-question"]
evidence: ["reproduction"]
watches: []
test: ""
queue: "666"
---

## Change

Stop looks for a second action, a repeated offer or paired values in the closing question. Stop can count ‘change input formats’ as a second action, but skips that bare-object pattern if a word such as `whether` or `that` appears before `or`. Stop ignores `or` inside a complete, single-line backtick or double-quoted span in the matched question. Offering to do nothing or to leave it as it is still asks for a go-ahead, even when the permission wording is repeated.

## Evidence

A work session began a build without a choice from the user. Before the fix, two local Stop replays blocked a choice between fixing a parser and changing its input format. Both passed afterward. Local yes/no offers, including the negative alternative, still blocked. Outward and rule-reserved questions and quoted examples still passed.

## Result

The user can choose the direction before work starts. Across seven local runs, median Stop time was 65 ms versus 8 ms for bare Python. No new hook process.

## Watch

Watch for missed choices and for single-action offers that pass as choices.

## Back-out

Revert the permission_question.py change.
