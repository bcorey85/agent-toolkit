---
type: "Change"
change_type: "added"
title: "Record how each reflect violation ended"
description: "A /reflect violation handed to /review findings= or commented on through /cc ends as fixed, declined or open on its own row."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-21T23:57:54-06:00"}
seq: 13
origin: "user"
kind: "procedure-rule"
components: ["script/reflect-rows", "script/fix-loop-end", "skill/review-findings", "skill/cc", "skill/audit"]
evidence: ["user rule"]
watches: []
proof: ["2026-12-22: a subagent followed the cc and review-findings skill texts in a throwaway repo; its output shows outcome --id <id> declined for the comment that turned a violation down, and seed then escape leaving the handed-over violation fixed"]
test: "tests/scripts/test_fix_loop_end.py::SeedAndEscapeTest.test_a_reported_finding_on_a_violations_line_closes_it_and_counts_it_once"
asked: "2026-12-21: asked by the user (tell a fixed, declined and open violation apart, and count a handed-over one once)"
unmeasured: "no work-log metric reads reflect rows, and no script test shows that a model follows the skills' outcome steps"
queue: "936"
---

## Change

The seed step of `fix_loop_end.py` ties a finding with no `reflect_id` to the one open violation on its branch, file and line. The escape step records fixed, or declined when the user rejected the finding, with telemetry off too. `/review findings=` (`claude/.claude/skills/review-findings/SKILL.md`) writes `ruled_by` on rejected findings and runs that step after every finished loop. `/cc` (`claude/.claude/skills/cc/SKILL.md`) passes a named violation id on and records a violation the user turns down. The review audit (`claude/.claude/skills/audit/review.md`) leaves both reflect row kinds out.

## Evidence

The user asked that a violation's outcome can be told apart and that one handed to a review is counted once.

## Result

A handed-over violation ends on its own row.

Proof run, 2026-12-22, one run in a throwaway repo with test row files and the text switch off: a `/cc` comment that
turned a violation down was recorded as declined; a change request on another violation's line went through seed and
escape and ended fixed, with the id attached by seed. The review loop between the two was not run, and no rejected
finding came up, so `ruled_by` is covered by the script test only. For the audit, selecting `kind` run and finding over
the same row file returned none of its reflect rows.

## Watch

-

## Back-out

Revert this change. Outcome rows already written keep their kind, which review readers do not select.
