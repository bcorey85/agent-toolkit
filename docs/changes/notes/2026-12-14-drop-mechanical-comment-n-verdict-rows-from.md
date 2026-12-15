---
type: "Change"
change_type: "removed"
title: "Drop mechanical Comment #n verdict rows from verifier_rows"
description: "verifier_rows no longer turns ticket comments into required Comment #n verdict labels or accepts no-criterion; plan-verifier reads ## Comments as normal ticket prose and flags only comments that add or change an AC."
generated: {"by": "antigravity/gemini-4-neon", "at": "2026-12-14T21:39:39-06:00"}
seq: 4
origin: "session-report"
kind: "fix"
components: ["script/verifier-rows", "script/queue-ticket", "agent/plan-verifier"]
evidence: ["session-report", "user-ruling"]
watches: []
test: "tests/scripts/test_verifier_rows_inputs.py::ResolveInputsTest.test_ticket_comments_do_not_become_required_labels"
asked: "2026-12-14: user approved collapsing mechanical Comment #n and no-criterion checks in verifier_rows and plan-verifier"
queue: "670"
---

## Change

Removed `ticket_comments` and its helpers from `plan_criteria.py` and `plan_format.py`, removed `NO_CRITERION` and `is_comment_row` from `verifier_report.py` and `verifier_rows.py`, removed `check_comments` and `COMMENTS_HEADING` refusals from `queue_ticket_text.py`, and updated `claude/.claude/agents/plan-verifier.md` and `claude/.claude/skills/_shared/review-loop.md` so `## Comments` stays in `00-ticket.md` as readable context without requiring one `Comment #n` / `no-criterion` row per comment.

## Evidence

Two session sightings on 2026-12-13 (#670) where `gh_queue.py claim` bookkeeping comments caused `verifier_rows.py record` to fail `/close-branch` with `NEEDS CHANGES (2 gaps)`. User ruled on 2026-12-14 to collapse the mechanical `Comment #n` / `no-criterion` check rather than add a claim-comment filter.

## Result

Ticket comments (including `gh_queue.py` claim comments and Jira chatter) no longer become required `Comment #n` labels or force `no-criterion` rows. `plan-verifier` still reads `## Comments` in `00-ticket.md` and flags any comment that adds or changes an AC.

## Watch

-

## Back-out

Restore `ticket_comments`, `NO_CRITERION`, `is_comment_row`, and the `Comment #n` prompt lines from the parent commit.
