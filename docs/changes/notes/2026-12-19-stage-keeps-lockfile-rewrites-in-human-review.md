---
type: "Change"
change_type: "fixed"
title: "Stage keeps lockfile rewrites in human review"
description: "A changed manifest no longer makes a lockfile rewrite safe to stage without review."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-19T20:51:22-06:00"}
seq: 7
origin: "session-report"
kind: "fix"
components: ["skill/stage"]
evidence: ["census"]
watches: []
test: "tests/scripts/test_stage_run.py::StageRunTest.test_lockfile_rewritten_with_its_manifest_stays_in_read"
queue: "828"
---

## Change

`claude/.claude/skills/stage/scripts/stage.mjs` no longer treats a manifest edit anywhere in the diff as verification of a lockfile. `claude/.claude/skills/stage/SKILL.md` drops the obsolete SAFE example.

## Evidence

The caller regression reformats a tracked package.json and package-lock.json together in a disposable Git repository. Before the fix, the jump queue listed only the manifest.

## Result

The same run now lists the lockfile under READ and leaves it unstaged. The existing escalation for a lockfile change without a manifest edit remains in place.

## Watch

-

## Back-out

Revert the classifier and description changes together. That restores automatic staging of unverified lockfile edits.
