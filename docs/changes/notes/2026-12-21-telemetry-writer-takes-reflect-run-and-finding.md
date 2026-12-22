---
type: "Change"
change_type: "added"
title: "Telemetry writer takes reflect run and finding rows without touching the audited repo"
description: "The review row writer takes gate=reflect, stores reflect-run and reflect-finding rows, and saves no snapshot for them."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-21T23:36:06-06:00"}
seq: 11
origin: "user"
kind: "user-rule"
components: ["script/append-jsonl-row", "skill/review"]
evidence: ["user rule"]
watches: []
test: "tests/scripts/test_log_review_finding.py::ReflectRowTest.test_reflect_rows_on_a_dirty_tree_have_their_own_kinds_and_add_no_ref_or_git_object"
asked: "2026-12-21: asked by the user (log the engineering violations /reflect reports)"
unmeasured: "no work-log metric reads reflect rows, and /reflect does not send them yet"
queue: "936"
---

## Change

`append-jsonl-row` has two new row types, `reflect_run` and `reflect_finding` (kinds `reflect-run` and `reflect-finding`, schema_version 1, in the review findings file). `log-review-finding` sends a `gate=reflect` row as one of them and skips the snapshot step, prune included. Its header now lists `strict=1` as common to run and finding rows.

## Evidence

A snapshot adds a ref and git objects to the repo, and a `/reflect` run has to leave the audited repo as it was.

## Result

Reflect rows are stored apart from review rows. `/reflect` does not send them yet.

## Watch

-

## Back-out

Revert this change. Rows already written keep their own kinds, which review readers do not select.
