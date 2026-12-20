---
type: "Change"
change_type: "fixed"
title: "Permission-question gate narrows tracker and session asks and passes refused-step approvals"
description: "The permission-question gate no longer passes a local ask that only names an issue or a session, and passes an ask to approve a step a hook or the auto-mode check refused."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-20T09:37:45-06:00"}
seq: 7
origin: "session-report"
kind: "fix"
components: ["script/permission-question", "script/turn-end-gate"]
evidence: ["verdict sweep"]
watches: []
test: "tests/scripts/test_permission_question.py::PermissionQuestionOutwardTest::test_asks_to_approve_a_refused_step_pass_while_redone_blocks_send_back"
queue: "822"
---

## Change

- A tracker ID counts as the write's target only when no preposition sits between the verb and it, so `update the tests for issue #814` is sent back while `update ticket #814` still passes.
- `session holding the checkout` counts only as the object of a close or stop verb with no preposition in the gap, so `stop tests for the session holding the checkout` is sent back.
- A new exempt ask passes a closing question when the reply names a refusal by a hook or the auto-mode check, not redone, and calls for the user's approval within the next two sentences.
- The label for a step that leaves this machine is reworded to match what the detector reads.
- Deleted the dead single-label branch of `format_exempt_list` and the comment that repeated the table docstring.

## Evidence

Verdict sweep over 401 rows: 17 verdict changes (4 now block, 9 intended passes, 4 tagged false passes), 0 mismatches. 0 verdict changes among the 220 permission-question test strings that existed before the new rows. The replies of the 3 seen sessions pass.

## Result

The ruled tracker, session and refused-step shapes block or pass as ruled; every earlier case passes unchanged.

## Watch

A refused-step false pass: a reply that names a refusal and the user's approval in passing, then closes on an unrelated local ask. No intake number counts it.

## Back-out

Revert the commit; the gate returns to the looser tracker and session matching and has no refused-step exemption.
