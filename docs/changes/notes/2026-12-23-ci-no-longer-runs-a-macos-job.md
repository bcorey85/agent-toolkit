---
type: "Change"
change_type: "removed"
title: "CI no longer runs a macOS job"
description: "The script-tests workflow drops its macOS job, so a missing GitHub macOS machine no longer blocks a landing."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-23T23:58:22-06:00"}
seq: 21
origin: "user"
kind: "user-rule"
components: ["script/github-run", "script/merge-gate"]
evidence: ["user request"]
watches: []
test: ""
asked: "2026-12-23: the user ruled that the macOS job goes from CI (relayed by the orchestrating session)"
proof: []
unmeasured: "A workflow job is not a prompt rule the rule meter can grade; the user ruled on the removal itself."
---

## Change

- `.github/workflows/script-tests.yml` loses the `macos` job. The summary job `script-tests` needs only the six parts, and its first step is now named "Fail unless every part succeeded".
- `lib/github_run.py` `SUMMARY_GATE_STEP` holds the new step name. The handling of a job that got no GitHub machine stays, because it covers any job.
- `README.md` no longer names macOS checks.

## Evidence

user request

The landing of this branch was blocked on 2026-12-23 because GitHub had no macOS machine for the job.

## Result

A landing waits only for the Linux parts. What is lost:

- Twelve test files no longer run on macOS: `test_bash_ast.py`, `test_git_discipline_gate.py`, `test_git_discipline_mutations.py`, `test_quality_check_cap.py`, `test_inline_interpreter_hint.py`, `test_wait_loop_gate.py`, `test_rg_path_gate.py`, `test_pipe_shell_check.py`, `test_memory_cap_scope.py`, `test_deferred_push_check.py`, `test_comment_bloat_gate.py` and `test_coder_gate.py`. They still run on Linux.
- That job installed no Python tree-sitter package, so it was the only CI run of those files on the tree-sitter CLI path of `lib/bash_ast.py`. On Linux two tests in `test_bash_ast.py` still cover that path.

The scripts keep their macOS support, and `install/tree-sitter-bash mac` stays.

## Watch

-

## Back-out

Revert this change.
