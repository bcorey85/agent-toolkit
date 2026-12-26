---
type: "Change"
change_type: "fixed"
title: "The planning dry run requires evidence before accepting a failed check"
description: "A missing tool behind a task runner now needs an answer, as does an unexplained failure. The planning dry run disables mise auto-installation."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-26T00:10:11-06:00"}
seq: 2
origin: "session-report"
kind: "fix"
components: ["script/criteria-dry-run", "shared/criteria-verdict", "shared/check-output", "skill/eng-spec"]
evidence: ["reproduction", "command run"]
watches: []
test: "tests/scripts/test_criteria_dry_run.py::EnvironmentFailureTest.test_a_failed_task_without_a_check_result_needs_an_answer"
proof: ["A local plan run in an isolated home: the task read both mise auto-install settings as false and offline as true. Missing programs under mise, make and just gave ENV; an opaque task failure gave BROKEN."]
unmeasured: "The dry run executes trusted commands, not sandboxed code. It cannot establish what an arbitrary recipe will do. No live project or model session was run."
---

## Change

The dry run reads task labels before judging startup diagnostics. It reserves an unflagged RED for a failed test count with supporting context or a direct check result, such as a missing file. A setup error, conflicting evidence or a failure the runner does not explain needs an answer. A zero-test flag no longer claims to know why no passed test was reported.

The dry run disables automatic tool installation by mise, suppresses uv sync and Python downloads, and sets offline or no-download options for common launchers. It checks the whole command before starting a step, including visible package changes and wrappers that can drop these settings. Refused commands have no return code. Phase 6 inspects tasks and scripts first and skips possible writes and installs.

## Evidence

A task runner was present but a tool it needed was missing. The planning dry run accepted the task failure as evidence of missing behavior and the runner tried to install tools.

## Result

With a substitute task runner, a labeled missing-tool message and an unexplained task failure both gave RED and the dry run exited 0 before the fix. They gave ENV and BROKEN with exit 1 after it. Local tasks with no requested tool versions confirmed the settings and the distinction between missing executables and failed checks. A build error without a test count was not accepted.

## Watch

A custom script can change its own environment or invoke an installer. Inspect it and skip it if uncertain. A runner with an unfamiliar failure format can require manual verification even when the test did run.

## Back-out

Revert the dry-run, command and result readers, the regression test and the Phase 6 procedure with its anchor.
