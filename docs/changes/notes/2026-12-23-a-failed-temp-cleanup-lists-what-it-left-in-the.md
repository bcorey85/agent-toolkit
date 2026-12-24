---
type: "Change"
change_type: "changed"
title: "A failed temp cleanup lists what it left in the folder"
description: "A test file that fails on a temp folder that is not empty lists what is still in the folder."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-23T23:21:17-06:00"}
seq: 20
origin: "session-report"
kind: "fix"
components: ["script/parallel-tests"]
evidence: ["census"]
watches: []
test: ""
queue: "1033"
---

## Change

When a failing test process's output holds `Directory not empty: '<folder>'`, `tests/parallel_tests.py` adds the paths still in that folder to the output, each with its size and modified time (UTC). The list stops at 5 folders and 20 paths per folder. A folder or path that cannot be read is listed as such and does not change the run's result.

## Evidence

census

Three CI runs failed with OSError 39 in a `TemporaryDirectory` cleanup: 51079436365 and 51129911393 (`test_refactor_flow_sweep`) and 51365843553 (`test_append_jsonl_row`). The traceback names the folder but not what is in it. Checked by hand with a throwaway test file that wrote a file back during removal: the output listed the folder and both new paths.

## Result

The next failure of this kind shows what was written into the folder. This does not fix the flake: bcorey85/agent-evals#1033 stays open, blocked until the next sighting.

## Watch

-

## Back-out

Revert this change. No saved state needs a repair.
