---
type: "Change"
change_type: "fixed"
title: "Reviewers read severity packs through check-labels and log full levels"
description: "The review loop gets the grading text from the label validator and passes full level names to the finding logger."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-14T21:48:11-06:00"}
seq: 6
origin: "session-report"
kind: "procedure-rule"
components: ["agent/review-loop", "script/review-row-vocab"]
evidence: ["procedure run"]
watches: []
proof: ["2026-12-14: check-labels --rules returned the core and each named pack. check-labels --finding for core:M3, code:S1 and core:N printed must-fix, should-fix and nit; log-review-finding --check accepted all three full levels."]
queue: "665"
---

## Change

`claude/.claude/skills/_shared/review-loop.md` names the check-labels --rules call for each lens. The row command lists the three level values `claude/.claude/scripts/lib/review_row_vocab.py` already prints.

## Evidence

The reviewer could not open the grading files using Read in auto mode. Rule letters used as levels failed the finding logger.

## Result

The validator serves the same grading text it uses to check IDs. M, S and N belong in rule IDs, not the level field.

## Watch

-

## Back-out

Revert the prompt and check-labels option together.
