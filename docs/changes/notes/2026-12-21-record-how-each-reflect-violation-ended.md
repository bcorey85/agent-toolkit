---
type: "Change"
change_type: "added"
title: "Record how each reflect violation ended"
description: "A /reflect violation handed to /review findings= or commented on through /cc ends as fixed, declined or open on its own row."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-21T23:57:54-06:00"}
seq: 13
origin: "user"
kind: "user-rule"
components: ["script/reflect-rows", "script/fix-loop-end", "skill/review-findings", "skill/cc", "skill/audit"]
evidence: ["user rule"]
watches: []
test: "tests/scripts/test_fix_loop_end.py::SeedAndEscapeTest.test_a_reported_finding_on_a_violations_line_closes_it_and_counts_it_once"
asked: "2026-12-21: asked by the user (tell a fixed, declined and open violation apart, and count a handed-over one once)"
unmeasured: "no work-log metric reads reflect rows, and no script test shows that a model follows the skills' outcome steps"
queue: "936"
---

## Change

The seed step of `fix_loop_end.py` ties a finding with no `reflect_id` to the one open violation on its branch, file and line. The escape step records fixed, or declined when the user rejected the finding, with telemetry off too. `/review findings=` writes `ruled_by` on rejected findings and runs that step after every finished loop. `/cc` passes a named violation id on and records a violation the user turns down. The review audit leaves both reflect row kinds out.

## Evidence

The user asked that a violation's outcome can be told apart and that one handed to a review is counted once.

## Result

A handed-over violation ends on its own row.

## Watch

-

## Back-out

Revert this change. Outcome rows already written keep their kind, which review readers do not select.
