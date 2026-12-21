---
type: "Change"
change_type: "fixed"
title: "branch_facts skips missing unwritten top-level session transcripts in turn mode"
description: "branch_facts.py turn mode skips missing unwritten transcripts at offset 0 with no pending bytes for top-level sessions as well as subagents."
generated: {"by": "antigravity/gemini-neon-medium", "at": "2026-12-20T23:59:56-06:00"}
seq: 14
origin: "session-report"
kind: "fix"
components: ["script/branch-facts"]
evidence: ["session report"]
watches: []
test: "tests/scripts/test_branch_facts.py::BranchFactsTest.test_stop_with_unwritten_session_transcript_logs_no_failure_while_pending_loss_still_fails"
queue: "888"
---

## Change

`record_turn_batch` in `claude/.claude/scripts/telemetry/branch_facts.py` drops the `source.include_sidechain` guard on its unwritten-transcript skip (`offset == 0 and pending is None and not exists`), while still failing when `pending` bytes are lost.

## Evidence

Session report: `branch_facts.py turn` logged `[Errno 2] No such file` on missing unwritten top-level session transcripts at close pass and `push_branch`.

## Result

Missing unwritten top-level session transcripts no longer write spurious `_failed.jsonl` rows, while pending-byte loss remains detected.

## Watch

-

## Back-out

Restore the `source.include_sidechain` condition in `branch_facts.py`.
