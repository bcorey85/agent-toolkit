---
type: "Change"
change_type: "fixed"
title: "main_checkout_dir returns a submodule's checkout folder"
description: "main_checkout_dir returns a git submodule's checkout folder instead of reading it as a bare repo."
generated: {"by": "claude-code/claude-sonnet-5-5", "at": "2026-12-13T19:29:32-06:00"}
seq: 12
origin: "user"
kind: "fix"
components: ["script/merge-gate"]
evidence: ["tests"]
watches: []
test: "tests/scripts/test_merge_gate.py::MergeGateTest.test_a_submodule_main_checkout_runs_the_gate_and_lands_a_lane"
queue: "598"
---

## Change

`main_checkout_dir` in `script_core.py` now asks git for the work tree of a common dir that is not named `.git`. A submodule's common dir under `.git/modules/` points at its checkout through `core.worktree`, so the function returns that checkout with is_bare unset. A true bare repo still returns its common dir with is_bare set.

## Evidence

`tests/scripts/test_merge_gate.py` covers a submodule as the main checkout: the gate runs and lands a lane.

## Result

`merge_gate.py` run from `~/.claude` as the agent-toolkit submodule gets past its trusted-checkout check instead of stopping with "is a linked worktree".

## Watch

-

## Back-out

Revert the `#598` PR commit.
