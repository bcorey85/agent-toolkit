---
type: "Change"
change_type: "fixed"
title: "A wording-only criterion change needs no user, and a request backs no weaker criterion test"
description: "A wording-only change to a user's criterion no longer looks as if it needs the user, and a reviewer's request no longer excuses a looser assertion in a test that covers a ticket criterion."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-29T08:37:30-06:00"}
seq: 5
origin: "session-report"
kind: "fix"
components: ["agent/test-reviewer", "agent/spec-criteria", "script/plan-check"]
evidence: ["judgment"]
watches: []
unmeasured: "No session has run on the new texts and the rule meter did not run."
queue: "1113"
---

## Change

- `plan_check.py` still refuses a reworded criterion that nothing backs. When the new criterion names the ticket line, the refusal now also says what is enough when no other result passes: the orchestrating session's `Standing ruling … covers: rewords` line. The check took that line before, but only asked for the user's sign-off.
- `plan_check.py owner` and `spec-criteria` say the same, as `CLAUDE.md` § Ticket Acceptance Criteria does. A reword that lets another result pass still needs the user.
- `test-reviewer`: a reviewer's earlier request never backs a looser or deleted assertion, or a skip, in a test that covers a ticket criterion. Only the ticket or a recorded ruling does, as `plan-verifier` already says. On any other test the request is enough, as before.

## Evidence

Two readers listed the texts that give different orders for one input. These two pairs were left open when the others were joined.

## Result

Not measured. What the check accepts is unchanged.

## Watch

-

## Back-out

Revert the commit.
