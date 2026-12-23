---
type: "Change"
change_type: "fixed"
title: "One shared file decides what proof an AC needs, and a forbidden test no longer counts by reading"
description: "The proof an AC needs is written once, a covering test that may not run no longer proves its AC by being read, and two script helpers have one copy."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-23T17:46:19-06:00"}
seq: 8
origin: "session-report"
kind: "fix"
components: ["agent/plan-verifier", "agent/test-reviewer", "agent/spec-criteria", "shared/review-loop", "shared/plan-format", "shared/closing-phases", "script/overload-retry", "script/fork-review"]
evidence: ["user-rule", "unproven"]
watches: []
test: ""
unmeasured: "No rule-meter run: the forbidden-test rule in the review loop and the pointers to the shared proof file in the five prompt files have no measured lift. The lane may not run a paid meter."
---

## Change

Five /reflect findings:

- `e246bda83ab30258`: the review loop's Step 7 still forbids a covering test that touches files outside the checkout. When no listed command runs the test of a testable ticket promise either, the verifier cites a safe run on the reviewed revision that shows the test passed, or marks the AC `missing` with the reason. Before, reading the test was enough. A test the close run will run is not missing for that reason.
- `c9be0ccc8bc392b8`: `skills/_shared/ac-proof.md` holds the decision about which proof a ticket AC needs. The plan-verifier, test-reviewer, spec-criteria, plan-format and closing-phases tell their reader to read it at the step that uses it, and keep only their own placement, severity, verdict names and evidence format. A ticket AC only a person can check now goes under `## Manual only` in spec-criteria too, as plan-format already said.
- `6a3373d01e5e3733`: the plan-verifier's "Ticket ACs" anchor row states the present rule, and the shared file is enrolled.
- `07378e6f4d385152`: `gates/overload_retry.py` reads a queued message through `loop_transcript.queued_command_attachment`.
- `3eafa14bb18e65ae`: `lib/transcript_time.py` `is_within_call` owns the call-window comparison. `full_check_receipt.targeted_evidence_in_call` and `fork_review_commands.stop_text_written_in_call` call it, and the stop check no longer builds a placeholder `TargetedCallScope`.

plan-format, closing-phases and spec-criteria lost filler words to stay inside the planning word budget.

## Evidence

The user approved the five /reflect findings. No bench or meter run backs the prompt text.

## Result

Only the first finding changes behavior. A hand run compared the old and new window and queued-message code on malformed input and found no difference, and a stop file counted only when it was written during the call. No import was added to the Stop hook: `overload_retry.py` already imported `loop_transcript`.

## Watch

-

## Back-out

Revert the commit.
