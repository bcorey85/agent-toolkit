---
type: "Change"
change_type: "changed"
title: "The close text says each rule once"
description: "close-branch is shorter: repeats and explanations are gone, and long paragraphs are lists. No rule changes."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T21:40:00-06:00"}
seq: 32
origin: "work-count"
kind: "user-rule"
asked: "2026-12-24: the user accepted that 2.0.0 ships this change without proof, and that work on the flow goes on after it"
components: ["skill/close-branch"]
evidence: ["user rule", "work log"]
watches: []
unmeasured: "No run has used the new text yet."
---

## Change

- `skills/close-branch/SKILL.md`: from 3,196 to about 3,000 words. Each rule stands once, at the step that uses it.
- The section "What NOT to do" is gone. Its three rules stand in the first line and in Step 5.
- What the last message names is listed only in Step 6.
- The lane's steps before cleanup are one numbered list in Step 7.

## Evidence

The text had grown by about 300 words over eight commits. Several rules stood in two or three places.

## Result

Same scripts, same guards, same order.

## Watch

-

## Back-out

Revert the commit.
