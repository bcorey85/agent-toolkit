---
type: "Change"
change_type: "changed"
title: "Derive toolkit release level and notes from change files"
description: "The toolkit release picks its level and notes from the change files added since the newest release."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-13T20:54:10-06:00"}
seq: 16
origin: "user"
kind: "fix"
components: ["script/toolkit-release"]
evidence: ["judgment"]
watches: []
test: "tests/scripts/test_toolkit_release_workflow.py::ToolkitReleaseWorkflowTest.test_auto_level_and_grouped_notes"
queue: "620"
---

## Change

The release workflow reads the change files added under docs/changes/notes since the newest v tag. A breaking note gives a major release, an added, changed, deprecated or removed note a minor one, and fixed or security notes a patch. The bump input defaults to auto and can only raise the level. The Release body lists the note titles grouped by type, in place of generated commit notes. A tip with no added change file is refused.

## Evidence

The workflow script runs end to end against a stub gh serving a temp git repo, in the new workflow test.

## Result

A dry run at master `5e2802a6` over the real notes since v1.0.0 (v1.0.0..5e2802a6) computes level minor and tag v1.1.0, with three Changed titles and one Removed title; a patch request is refused naming minor.

## Watch

-

## Back-out

-
