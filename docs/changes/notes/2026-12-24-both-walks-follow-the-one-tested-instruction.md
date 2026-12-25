---
type: "Change"
change_type: "changed"
title: "Both walks follow the one tested instruction"
description: "The phase stop and the close walk the change from one shared file, which explains and does not judge."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-24T17:03:09-06:00"}
seq: 20
origin: "user"
kind: "user-rule"
components: ["skill/code", "skill/close-branch"]
evidence: ["user rule"]
watches: []
asked: "2026-12-24: the tested walk instruction wins over ours; asking what to question in each stop made writers invent faults"
unmeasured: "The text was tested in a walk trial; the two skills that point to it have not been run."
---

## Change

`skills/_shared/walk.md` holds the walk. `skills/code/SKILL.md` and `skills/close-branch/SKILL.md` point to it. A suspected fault no longer goes in a stop.

## Evidence

In the walk trial, "what to question" in a stop made writers invent faults.

## Result

Not measured in the two skills.

## Watch

-

## Back-out

Revert the commit.
