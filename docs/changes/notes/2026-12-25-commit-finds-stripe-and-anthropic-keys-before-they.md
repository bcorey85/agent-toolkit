---
type: "Change"
change_type: "fixed"
title: "/commit finds Stripe and Anthropic keys before they are committed"
description: "The secret scan in /commit now stops on Stripe, Anthropic and OpenAI project keys."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T00:10:53-06:00"}
seq: 1
origin: "session-report"
kind: "fix"
components: ["skill/commit"]
evidence: ["real run"]
watches: []
test: ""
---

## Change

`skills/commit/SKILL.md`, step 3: the secret scan also finds Stripe keys (secret, restricted and webhook), Anthropic keys and OpenAI project keys. The patterns it already had are unchanged.

## Evidence

real run: five kinds of planted keys staged in a small repo; the old pattern named none of them, only the AWS control.

## Result

With the new pattern all five and the control are named. An environment variable name and an ordinary slug are not.

## Watch

-

## Back-out

Revert the commit.
