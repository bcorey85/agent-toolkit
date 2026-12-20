---
type: "Change"
change_type: "changed"
title: "Audit review reads finding text rows, newest per finding id"
description: "/audit review lists finding_text rows in finding-text.jsonl as one of its inputs, joined to review_finding rows by finding_id, newest row per id."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-20T00:04:52-06:00"}
seq: 5
origin: "user"
kind: "procedure-rule"
components: ["skill/audit"]
evidence: ["log-review-finding run"]
watches: []
asked: "2026-12-19: the user ruled that every reviewer finding sends back its full text so agent-evals can check the severity rubrics."
proof: ["2026-12-19: the worktree's claude/.claude/skills/review/log-review-finding, run in a scratch git repo with the telemetry switch on and temp REVIEW_FINDINGS_FILE and FINDING_TEXT_FILE, printed one finding_id and wrote one finding_text row with that finding_id, the plain file and the text, beside its review_finding row: the join this input line names."]
queue: "842"
---

## Change

`claude/.claude/skills/audit/review.md` lists a new input: `finding_text` rows in `finding-text.jsonl`, written by `log-review-finding`, joined to `review_finding` rows by `finding_id`; the newest row per `finding_id` counts, and a finding logged without text has none.

## Evidence

The proof run wrote the finding_text row and its review_finding row with the same finding_id.

## Result

An audit can read each finding's text beside its label.

## Watch

-

## Back-out

Remove the input line.
