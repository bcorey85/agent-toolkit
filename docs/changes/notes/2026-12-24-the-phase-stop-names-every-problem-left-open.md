---
type: "Change"
change_type: "changed"
title: "The phase stop names every problem left open"
description: "The stop asks first for every problem found and left open, then for what could not be settled."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-24T16:55:25-06:00"}
seq: 18
origin: "user"
kind: "user-rule"
components: ["skill/code"]
evidence: ["user rule", "work log"]
watches: []
asked: "2026-12-24: the stop must tell the person the problems that were found and left open"
unmeasured: "No round has run on the changed line; the user ruled it."
---

## Change

The `Still uncertain:` line of the stop in `skills/code/SKILL.md` asks first for every problem found and left open.

## Evidence

On a real run an open race found in a phase was never told to the person.

## Result

Not measured yet.

## Watch

-

## Back-out

Revert the commit.
