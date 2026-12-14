---
type: "Change"
change_type: "fixed"
title: "Check the current code stop independently of phase review"
description: "A completed review no longer substitutes for a recoverable /code report after phase start."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-13T23:29:17-06:00"}
seq: 21
origin: "session-report"
kind: "fix"
components: ["script/fork-review", "skill/code"]
evidence: ["reproduction"]
watches: []
test: "tests/scripts/test_fork_review_gate.py::ForkReviewGateTests.test_resumed_phase_cannot_hand_back_a_tick_in_place_of_its_new_stop"
---

## Change

`claude/.claude/scripts/lib/fork_review.py` checks recovery separately from review in both handback hooks. For a successful phase start the latest successful stop Write must still match the report in that checkout after the coder and tick. A new Write supersedes the old one. A completed report cannot use a superseded incomplete stop to skip review. `claude/.claude/skills/code/SKILL.md` distinguishes no-run replies and named lane reporting, and asks for each applied finding's disposition against the final tree.

The saved base name lives in `claude/.claude/scripts/lib/code_run_names.py`. When setup fails after printing the saved base in the same shell call, the matching output still identifies a start. Suppressed output cannot establish that. SubagentStop still checks only once to prevent an infinite retry. If no current report survives, the caller should mark the reply unsaved, not reuse an older stop.

## Evidence

With a checked plan and successful tick but only the previous stop, both hooks passed the resumed fork. A parent notification can carry an entire answer without saving it for resume. This is a recovery defect, not proof the parent lost the reply.

## Result

Replayed both hook commands with a BILL-212 plan and synthetic tool records. The updated checks rejected a missing, failed, mismatched or wrong-checkout stop and accepted a fresh report, an explicit incomplete stop and a no-run exit. False completion without review stayed blocked. These are command results, not measurements of handback quality, named-session receipt or the accuracy of reported fixes. Native comparison remains pending.

On ordinary and linked checkouts, both hooks originally passed a failed setup call containing a successful start's base. Both now request a current report.

## Watch

Check a real caller's result, the named recipient when present and the final tree after repairs. Inspect false blocks after a good Write, especially in linked worktrees and on cancellation.

## Back-out

Revert the handback change and its routing instructions. No new hooks or storage.
