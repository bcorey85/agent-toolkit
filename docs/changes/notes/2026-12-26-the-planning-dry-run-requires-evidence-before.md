---
type: "Change"
change_type: "fixed"
title: "The planning dry run shows the output behind each RED"
description: "A missing tool behind a task runner can now read ENV. RED includes a line of evidence for the planner to judge, even when no test exists yet."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-26T00:10:11-06:00"}
seq: 2
origin: "session-report"
kind: "fix"
components: ["script/criteria-dry-run", "shared/criteria-verdict", "shared/check-output", "skill/eng-spec"]
evidence: ["reproduction", "command run"]
watches: []
test: "tests/scripts/test_criteria_dry_run.py::EnvironmentFailureTest.test_a_missing_tool_behind_a_task_runner_needs_an_environment_fix"
proof: ["Ten everyday pre-build failures all printed RED with the relevant output line. Three container commands reached a substitute Docker executable. In an isolated home, mise reported both auto-install settings false and offline true; missing executables behind mise, make and just gave ENV."]
unmeasured: "The commands are not sandboxed. No real container or live project was used. No model run checked how the planner interprets the evidence."
---

## Change

The dry run strips task labels before reading startup diagnostics. For each RED it prints one output line, or says there was no output. Phase 6 checks whether the planned change explains the failure and investigates when that is unclear. A failing command does not have to report a failed test: before a build the test file itself may be missing.

The dry run disables mise auto-installation, suppresses uv sync and Python downloads, and sets offline or no-download options for common launchers. It does not guess whether a command will install something. Inspect commands and their recipes first and skip possible writes or installs.

## Evidence

A task runner was present but a tool it needed was missing. The planning dry run showed RED without the reason, and the runner tried to install tools.

## Result

A substitute task runner reported a missing program with a task label and exited 1. Before the fix the dry run showed RED and exited 0. Now it names the tool, reports ENV and exits 1. A missing pytest file still gives RED, with the file-not-found line. An unexplained task failure shows what the runner actually printed.

## Watch

One excerpt can miss the cause. A failed-test summary alongside a startup error can still read RED. The exit status alone does not settle it. Scripts and containers can ignore or replace the inherited settings.

## Back-out

Revert the dry-run and output changes, the task-runner regression and the Phase 6 procedure with its anchor.
