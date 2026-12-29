---
type: "Change"
change_type: "changed"
title: "The signal to split a pull request comes at 2,000 lines"
description: "The signal to split a ticket into several pull requests comes at 2,000 changed lines of feature code, not 1,000. Tests, docs, config and generated files still do not count."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-28T20:24:24-06:00"}
seq: 31
origin: "user"
kind: "user-rule"
components: ["skill/eng-spec", "skill/code", "skill/pull-ticket"]
evidence: ["user rule"]
watches: []
asked: "2026-12-28: raise the size at which the toolkit proposes several pull requests to 2,000"
unmeasured: "A threshold the user sets. No bench."
queue: "none"
---

## Change

The number goes from 1,000 to 2,000 in the four places that hold it:

- `pull-ticket/SKILL.md`: the size line lists the parts that could ship alone from 2,000 on.
- `eng-spec/phases/5-interview.md` § Scope warning: planning proposes several pull requests from 2,000 on when parts can ship alone. The other reason for the warning, one requirement that drives most of the work, is unchanged.
- `_shared/plan-format.md`: a planned branch stays under 2,000.
- `code/SKILL.md` § Size: a build with no forecast asks what can ship now once it will pass 2,000.

A phase still aims for about 200 lines a sitting.

## Evidence

- The user's rule. It replaces the limit of 2026-12-25.

## Result

Not measured.

## Watch

-

## Back-out

Revert the commit.
