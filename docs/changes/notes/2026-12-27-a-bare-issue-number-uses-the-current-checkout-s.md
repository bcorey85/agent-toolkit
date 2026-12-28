---
type: "Change"
change_type: "fixed"
title: "Bare issue numbers use the checkout, and the planning dry run flags broken mise shims"
description: "A bare issue number defaults to the checkout's GitHub origin. A tool that mise cannot start through its shim reads ENV, not RED."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-27T18:41:48-06:00"}
seq: 4
origin: "session-report"
kind: "fix"
components: ["script/queue-ticket", "script/criteria-dry-run", "shared/check-output"]
evidence: ["reproduction", "command run"]
watches: []
test: "tests/scripts/test_criteria_dry_run.py::EnvironmentFailureTest.test_a_missing_tool_behind_a_task_runner_needs_an_environment_fix"
---

## Change

`queue_ticket.py` reads a bare number in the repository named by `--repo`, then `GH_QUEUE_REPO`, then the GitHub `origin` of the current checkout. An issue URL or `owner/name#n` names its own repository.

When mise reports that a tool's shim is invalid, the planning dry run flags an environment failure. An exit code of 1 alone does not identify a missing tool.

## Evidence

The ticket command stopped at a bare number even in a checkout with a GitHub origin.

With no installed tool behind the `uv` shim, mise 2026.12.13 printed `mise ERROR uv is not a valid shim.` and exited 1. The dry run reported RED and accepted the failed check.

## Result

From a checkout subdirectory, the command passed the right repository to a stand-in for `gh` and wrote the matching source URL. Without a GitHub origin it named both overrides, called no `gh` and wrote nothing.

In an isolated directory, both plain and task-prefixed mise output gave ENV for the broken shim. A task that ran and failed its file check still gave RED.

## Watch

In a fork, `origin` may not own the issue. Name the upstream repository explicitly in that case.

## Back-out

Revert the shim diagnostic and the ticket lookup separately. Pass `--repo` for bare numbers.
