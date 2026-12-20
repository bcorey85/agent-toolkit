---
type: "Change"
change_type: "changed"
title: "Collapse coder_gate.py and split coder-gate and gate-commands tests"
description: "Extract coder_gate outcome classification and command-refusal helpers into lib modules and split the over-limit coder-gate and gate-commands test files."
generated: {"by": "antigravity/gemini", "at": "2026-12-19T21:23:45-06:00"}
seq: 7
origin: "session-report"
kind: "fix"
components: ["script/coder-gate"]
evidence: ["tests"]
watches: []
test: ""
queue: ["823", "824", "825"]
asked: "2026-12-19: user asked to fix all queued collapse issues in batches"
---

## Change

Extracted outcome classification, failure sorting, and hand-back/denial formatting from `claude/.claude/scripts/code/coder_gate.py` into `claude/.claude/scripts/lib/coder_gate_outcomes.py`, and moved command-scope refusal helpers into `claude/.claude/scripts/lib/coder_gate_commands.py`. Preserved all external CLI and import contracts on `coder_gate.py`. Split `tests/scripts/test_coder_gate.py` into `test_coder_gate.py` and `test_coder_gate_outcomes.py` (sharing `CoderGateRepoCase` in `coder_gate_test_support.py`), and split `tests/scripts/test_gate_commands.py` into `test_gate_commands.py` and `test_gate_commands_packages.py` with every existing test case preserved unchanged.

## Evidence

Ran `bash tests/lint.sh` on all changed and added files and `python3 tests/parallel_tests.py` across all 13 affected and split test files.

## Result

All split files are well under the 800-line limit (`coder_gate.py`: 871 -> 608, `test_coder_gate.py`: 904 -> 405 + 471, `test_gate_commands.py`: 829 -> 451 + 411) with lint and tests green.

## Watch

-

## Back-out

Revert the commit.
