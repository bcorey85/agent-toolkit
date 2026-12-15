---
type: "Change"
change_type: "changed"
title: "Release workflow refuses patch bump for non-patch change kinds"
description: "The toolkit release workflow requires at least a minor bump when any added change file has a kind other than fix or procedure-rule."
generated: {"by": "agy/gemini-4-neon", "at": "2026-12-14T08:14:47-06:00"}
seq: 1
origin: "session-report"
kind: "fix"
components: ["script/toolkit-release"]
evidence: ["judgment"]
watches: []
test: "tests/scripts/test_toolkit_release_workflow.py::ToolkitReleaseWorkflowTest.test_non_patch_kind_forces_minor_and_refuses_patch"
queue: "645"
---

## Change

The release workflow now parses and validates the required `kind` field on every change file added since the newest `v*` tag. Any note whose `kind` is not `fix` or `procedure-rule` forces at least a `minor` bump (taking the higher of the `change_type` and `kind` rules), and a lower `patch` override is refused while naming the non-patch kind files.

## Evidence

Verified with failing-first tests in `tests/scripts/test_toolkit_release_workflow.py` and a dry run over all 16 real change notes since `v1.0.0`.

## Result

A behavior change (`structured`, `open`, `step-removal`, or `user-rule`) marked `change_type: fixed` can no longer ship as a patch release and corrupt minor-line pooling.

## Watch

-

## Back-out

-
