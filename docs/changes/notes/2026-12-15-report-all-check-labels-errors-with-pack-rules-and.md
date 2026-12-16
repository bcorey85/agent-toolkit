---
type: "Change"
change_type: "fixed"
title: "Report all check-labels errors with pack rules and fix valid findings after label retry"
description: "Report all invalid findings with valid pack rule IDs in check-labels and proceed to Step 5 fixes when only label validation still fails after one retry."
generated: {"by": "antigravity/gemini-4-neon", "at": "2026-12-15T22:56:00-06:00"}
seq: 8
origin: "session-report"
asked: "2026-12-16: the user told the orchestrating session to merge every non-bench queue item, these fixes included, for the morning toolkit release."
kind: "fix"
components: ["script/review-row-vocab", "shared/review-loop"]
evidence: ["procedure run"]
watches: []
test: "tests/scripts/test_review_row_vocab.py::ReviewRowVocabTest.test_check_labels_reports_all_invalid_findings_with_pack_rules"
queue: "752"
---

## Change

`claude/.claude/scripts/lib/review_row_vocab.py` now lists the pack's defined rule IDs on undefined-rule and `test-gap`/`weak-assertion` pack errors (`unknown_rule_problem`, `graded_fields`), collects every per-finding error across one `check-labels` call, and checks route rules via `_route_problems` across all raw `--finding` entries (including nits alongside an invalid `fix`) so every route error reports its `findings[idx]`. `claude/.claude/skills/_shared/review-loop.md` keeps the hard stop when a retried report is absent or drops any non-nit finding, but when the report is complete and only `check-labels` still fails after one retry, keeps every finding under its reported heading, drops `level` and `rule_id` on each rejected finding (replacing any invalid or missing `class` with `other`), re-runs `check-labels` once on any remaining findings, records the label error in `<state>`, continues to Step 5, and logs those rows in `## Rows` without `level=`/`rule_id=` (and with `class=other` if invalid or missing).

## Evidence

In a live `/code` review loop, a valid test-reviewer finding failed label pairing twice (`core:M3`, then `code:S1`), halting the loop before Step 5 with no fix pass. `log-review-finding --check` verified finding rows accept omitted `level=` and `rule_id=`.

## Result

Reviewers see every failing index and the valid pack rule IDs on the first validation failure, and a persistent label mismatch on a valid finding no longer blocks its fix pass.

## Watch

-

## Back-out

Revert `claude/.claude/scripts/lib/review_row_vocab.py`, `tests/scripts/test_review_row_vocab.py`, and Step 4 / `## Rows` in `claude/.claude/skills/_shared/review-loop.md`.
