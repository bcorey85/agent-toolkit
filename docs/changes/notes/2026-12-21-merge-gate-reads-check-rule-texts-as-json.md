---
type: "Change"
change_type: "changed"
title: "merge_gate reads check-rule-texts as JSON"
description: "lib/rule_text_check.py reads check-rule-texts --json output instead of parsing printed text with regexes, and direct_check_pass moves into land_lane.py with remote_base_ref moved to lib/git_calls.py."
generated: {"by": "agy/gemini-neon", "at": "2026-12-21T21:59:24-06:00"}
seq: 9
origin: "session-report"
kind: "fix"
components: ["script/merge-gate", "script/land-lane"]
evidence: ["tests/scripts/test_merge_gate_checks.py"]
watches: []
test: "tests/scripts/test_merge_gate_checks.py::MergeGateChecksTest.test_rule_meter_without_json_flag_refuses"
queue: "922"
---

## Change

`claude/.claude/scripts/lib/rule_text_check.py` now runs `rule_meter.py check-rule-texts --json` and parses the JSON array (`[]` on exit 0, `[{"id", "reason"}]` on exit 1), deleting both text regexes. Any unreadable JSON, empty reply, mismatched exit code, or usage error (including an `agent-evals` checkout lacking `--json`) fails closed; only a missing `agent-evals` script passes with a note. `direct_check_pass` moves into `claude/.claude/scripts/tools/land_lane.py`, and `remote_base_ref` moves into `claude/.claude/scripts/lib/git_calls.py` for `land_lane.py`, `merge_gate.py`, and `merge_gate_revert.py`.

## Evidence

Structure review of #913 (#922): parsing another script's printed text with regexes violates the JSON data contract between scripts, and `land_lane.py` was at its 800-line limit.

## Result

Against lane 916's `check-rule-texts --json`, a clean checkout passes and a checkout missing `coder.md` rule text refuses with CM01 and CM02, matching the before behavior. Against an `agent-evals` checkout lacking `--json` (exit 2), `check_lane` refuses rather than reading clean. Affected test files pass (155 tests across 5 files) and `tests/lint.sh` passes.

## Watch

None: tests pin the JSON parsing, crash, and missing-`--json` refusal.

## Back-out

Revert the commit.
