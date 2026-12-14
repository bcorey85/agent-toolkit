---
type: "Change"
change_type: "changed"
title: "Cut on-demand semver toolkit releases in place of weekly tags"
description: "Toolkit releases are vMAJOR.MINOR.PATCH tags cut on demand from a tested master tip, and the telemetry stamp records them."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-13T20:01:33-06:00"}
seq: 13
origin: "user"
kind: "fix"
components: ["script/append-jsonl-row", "script/toolkit-release"]
evidence: ["user ruling", "procedure run"]
watches: []
test: "tests/scripts/test_append_jsonl_row.py::AppendJsonlRowTest.test_toolkit_version_names_the_nearest_semver_release_and_ignores_weekly_tags"
queue: "605"
---

## Change

`.github/workflows/toolkit-release.yml` runs on `workflow_dispatch` with a `bump` choice (patch, minor, major). It releases the master tip only when a script-tests run on that exact SHA succeeded, computes the next version from the newest `vN.N.N` tag (none: `v1.0.0`), creates the tag ref (a POST that fails on an existing ref, so no tag moves) and a GitHub Release with generated notes. The workflow refuses a tip whose v tag already has a GitHub Release; a tagged tip with no Release gets the Release only, so one commit never holds two release tags. Any number of releases a week. The dispatch checks the SHA itself because a `workflow_run` event carries no inputs, so the bump could not reach it; this adds `actions: read` beside `contents: write`.

`append-jsonl-row` stamps `toolkit_release` from the nearest first-parent `v*` tag. Its jq filter no longer drops every tag that is not a weekly one. Old `toolkit-YYYY-Www` tags stay and are ignored; old rows keep their values. README § Updating states the semver contract.

## Evidence

User ruled 2026-12-13: weekly tags allow one release a week and block hotfixes; teammates use the toolkit, so releases use semver. A run of the writer in a tagged scratch clone showed the jq weekly check nulled `v1.0.0`; the new test fails on the old writer and passes on the new one. The version computation was dry-run on none, v1.0.0, v1.2.3 and a mixed set with a weekly tag.

## Result

Hotfixes can ship the same day. Branch recaps and review runs record the semver release they ran on.

## Watch

None: a release workflow and a stamp format, checked by the first v1.0.0 release and the test.

## Back-out

Revert the workflow, writer and README. Keep every tag and historical row.
