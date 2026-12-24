---
type: "Change"
change_type: "removed"
title: "The /audit skill is deleted"
description: "The /audit skill and its three lanes are gone; the scripts that write the logs it read stay."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-23T23:39:40-06:00"}
seq: 20
origin: "user"
kind: "user-rule"
components: ["skill/audit"]
evidence: ["census"]
watches: []
asked: "2026-12-23: cut the whole audit skill, ruled at 23:35:40 -06:00"
queue: ["1055", "1034"]
---

## Change

The `audit` skill is deleted: its usage, skills and review lanes. The README no longer names it. The writers of the logs it read and `ccusage-breakdown` stay.

## Evidence

census: `/audit` was 3 of 5,227 skill calls in the work logs, all on 2026-07-16.

## Result

Not measured after the change.

## Watch

-

## Back-out

Revert the commit.
