---
type: "Change"
change_type: "added"
title: "Planning, the ticket pull and each stop show how large the change is"
description: "A ticket that is too large to review shows before the build. From 1,000 changed lines on, planning proposes several pull requests when parts can ship alone, the ticket pull names those parts, and each stop of a build compares the branch with the estimate."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T22:00:00-06:00"}
seq: 25
origin: "user"
kind: "user-rule"
components: ["skill/eng-spec", "skill/code", "skill/pull-ticket"]
evidence: ["user rule"]
watches: []
asked: "2026-12-25: the user gets very large pull requests, learns only at the end that a ticket was too big, and agreed to a size check at the ticket pull and at every stop, with a split proposed in planning"
unmeasured: "Nobody has tested how close the estimates come. The number 1,000 is published guidance, not a measured limit. Compare estimate and result on the next tickets."
---

## Change

- `eng-spec/phases/5-interview.md` § Scope warning has a number. It estimates a range of lines added plus deleted, setup and tests included, generated files apart. When the range reaches 1,000 and parts can ship alone, it proposes pull requests that each work if the next never comes, and plans the first. Without such parts it does not ask.
- `eng-spec/templates/spec-template.md`: the plan's header holds the range in a `> Size:` line.
- `pull-ticket/SKILL.md`: a quick size estimate with the biggest unknown, and the parts that could ship alone. It does not wait for an answer.
- `code/SKILL.md`: every stop has a `Size` line, the branch now against the estimate. When the branch will pass it, the stop asks what can ship now. A task without a plan gets the estimate before the first edit.
- `_shared/plan-format.md`: after the walking skeleton come the phases that cost most when wrong: stored data, access, sends, races.
- To make room, a sentence on vertical slices in `6-finalize.md` is gone. `plan-format.md` holds the same rule.

## Evidence

user rule: the user agreed to the two size checks and asked for the critical parts to come first, 2026-12-25.

Why 1,000: Google's guidance for small changes calls 100 lines usually reasonable and 1,000 usually too large, tests included. It is advice, not a finding.

## Result

Not measured. Of 11 finished work branches in the logs, 6 had over 1,000 changed lines, generated files included.

## Watch

-

## Back-out

Revert the commit.
