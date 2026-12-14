# agent-evals#605: On-demand semver toolkit releases

- **Status**: Accepted
- **Ticket**: agent-evals#605
- **PR**: [agent-toolkit#6](https://github.com/bcorey85/agent-toolkit/pull/6)
- **Date**: 2026-12-13
- **Reversibility**: two-way door — tags and old telemetry rows stay; reverting the workflow and writer restores the weekly scheme.

## TL;DR

Toolkit releases are `vMAJOR.MINOR.PATCH` tags cut by a manual dispatch, any number a week, in place of one `toolkit-YYYY-Www` tag a week. The dispatch checks the master tip's script-tests run itself, because a `workflow_run` trigger cannot carry the bump choice. The telemetry stamp now records the nearest `v*` tag.

## Problem

The weekly tag allowed one release per UTC week, cut automatically from the first tested master tip. A hotfix (#603) had to reach the work machine the next day, and the week's tag was already cut. Teammates also use the toolkit, so a release name has to say whether an update breaks them.

`append-jsonl-row` stamped `toolkit_release` only for names that passed a weekly-tag check in jq, so any other tag scheme would have been recorded as null.

## Decision

`.github/workflows/toolkit-release.yml` runs on `workflow_dispatch` with a `bump` choice (patch, minor, major). It reads the master tip, requires a successful script-tests run on that exact SHA, computes the next version from the newest `vN.N.N` tag (`v1.0.0` when there is none), creates the tag with a POST that fails on an existing ref, and runs `gh release create --generate-notes`. A tip that already has a released v tag is refused. A tip with a v tag but no Release gets the Release only, so a failed create can be retried.

`append-jsonl-row` describes with `--match 'v[0-9]*.[0-9]*.[0-9]*'` and keeps whatever the bash regex accepts. The README states the contract: major for a removed or renamed skill, command or agent, or a new required install or config step; minor for a new skill, agent or behavior; patch for fixes.

## Alternatives rejected

- **Keep `workflow_run` on a passing dispatched script-tests run** — a `workflow_run` event carries no inputs, so the bump choice could not reach the release job without a second dispatch or a state file. Checking the SHA's run from the release dispatch needs one extra read-only scope (`actions: read`) and has fewer moving parts.
- **Keep calendar tags but allow several a week** — a date name cannot tell teammates whether an update breaks their setup; semver can.

## Assumptions

- Valid while only this workflow creates `v*` tags, as lightweight tags; a hand-made annotated or pre-release tag slips past the tip check and can blank the stamp.
- Valid while script-tests ignores pushes to master, so a master tip is tested by a dispatched run.
- Revisit if releases need pre-release tags (`-rc`): neither the version logic nor the stamp regex accepts them.

## Watch out for

- The version logic is inline bash in the workflow, untested by CI, because the job must not check out code. It was dry-run by hand.
- The dotfiles pin bump must pick `v*` tags by version sort; that half lives in dotfiles.
- Old `toolkit-YYYY-Www` tags stay; commits after them and before the first `v*` tag stamp a null release.
