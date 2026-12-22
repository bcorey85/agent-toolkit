---
type: "Change"
change_type: "fixed"
title: "Log all deferred close-branch findings and fix deferred_findings.py"
description: "Close-branch Step 5 now logs all Step 3 deferred findings, deferred_findings.py deduplicates by newest finding_id and joins finding-text.jsonl descriptions, and Step 6 replaces phantom follow-up prose with honest Deferred findings plus an optional prompt."
generated: {"by": "antigravity/gemini-4-neon", "at": "2026-12-21T21:58:27-06:00"}
seq: 9
origin: "session-report"
kind: "fix"
components: ["skill/close-branch"]
evidence: ["tests", "session report"]
watches: []
test: "tests/scripts/test_deferred_findings.py::DeferredFindingsTest.test_superseded_finding_id_drops_from_deferred"
queue: "886"
---

## Change

- `claude/.claude/scripts/lib/review_findings_file.py`: add `finding_text_path()` beside `findings_path()` for `FINDING_TEXT_FILE` / `~/.claude/finding-text.jsonl`.
- `claude/.claude/scripts/tools/deferred_findings.py`: take the newest row per `finding_id` so superseded findings drop out, and join `finding-text.jsonl` when `desc` is absent on `review-findings.jsonl`.
- `claude/.claude/skills/close-branch/SKILL.md`: keep blocking-only Step 3 triage, log non-smell Step 3 deferred findings in Step 5 with `scope=branch-exit` and `gate=branch-exit`, and replace the phantom consolidated follow-up item in Step 6 `Open items` with honest `Deferred findings` plus an optional prompt when `should-fix` items were deferred.
- `tests/scripts/test_deferred_findings.py`: cover superseded `finding_id` filtering and `finding-text.jsonl` description joins.

## Evidence

Session report (#886, 2026-12-20): `/close-branch` Step 3 deferred two should-fix findings to recap prose while `deferred_findings.py` printed `deferred: none`.

## Result

`deferred_findings.py` reports active deferred findings with descriptions and drops superseded rows; `/close-branch` recap no longer promises an unfiled follow-up.

## Watch

-

## Back-out

Revert the changes to `review_findings_file.py`, `deferred_findings.py`, `close-branch/SKILL.md`, and `test_deferred_findings.py`.
