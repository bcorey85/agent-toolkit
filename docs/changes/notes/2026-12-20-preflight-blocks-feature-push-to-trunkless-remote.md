---
type: "Change"
change_type: "fixed"
title: "Preflight blocks feature push to trunkless remote and push_branch refreshes origin HEAD"
description: "git_preflight --push refuses a brand-new feature branch push when the remote has no trunk branch, and push_branch refreshes refs/remotes/origin/HEAD before its remote default-branch check."
generated: {"by": "antigravity/gemini-neon-medium", "at": "2026-12-20T23:59:53-06:00"}
seq: 11
origin: "session-report"
kind: "fix"
components: ["script/git-preflight", "script/push-branch"]
evidence: ["session report"]
watches: []
test: "tests/scripts/test_git_preflight.py::GitPreflightTest.test_push_refuses_feature_branch_when_remote_has_no_trunk_and_allows_initialized_remote"
queue: "876"
---

## Change

`git_preflight.py` checks `git ls-remote --symref <remote> HEAD refs/heads/main refs/heads/master` when fetching a brand-new non-trunk branch reports a missing remote ref, and refuses the push when the remote has no trunk commit. `push_branch.py` runs a best-effort `git remote set-head <remote> --auto` (fetching the remote default branch first if not yet fetched locally) before checking `remote_default_branch`.

## Evidence

Session report: pushing a feature branch to an empty GitHub remote made it the remote default branch, and stale local `refs/remotes/origin/HEAD` kept blocking pushes after remote correction.

## Result

Feature pushes to uninitialized remotes fail preflight with the trunk-first fix, ordinary first feature pushes to initialized remotes still pass, and `push_branch` recovers automatically after a remote default-branch change.

## Watch

-

## Back-out

Revert the trunk-presence check in `git_preflight.py` and the `origin/HEAD` refresh in `push_branch.py`.
