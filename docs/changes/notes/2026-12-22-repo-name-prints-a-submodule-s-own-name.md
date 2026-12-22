---
type: "Change"
change_type: "fixed"
title: "repo-name prints a submodule's own name"
description: "repo-name prints a submodule's own name, not `modules`."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-22T07:54:32-06:00"}
seq: 1
origin: "session-report"
kind: "fix"
components: ["script/repo-name"]
evidence: ["session report"]
watches: []
test: "tests/scripts/test_repo_name.py::RepoNameTest.test_a_submodule_prints_its_own_name_from_its_checkout_and_a_linked_worktree"
asked: "2026-12-22T13:50:00Z: the user picked the /stage note wording (#941) and the repo name fix (#945) to do, from a list that described each one"
queue: "945"
---

## Change

`tools/repo-name` asks a git common dir that is not named `.git` for its checkout and prints that folder's name. A bare common dir, a plain repo, its worktrees and a folder outside git print what they did before, also inside a git hook, where git exports GIT_DIR.

## Evidence

A submodule checkout printed `modules`, so rows from every submodule shared one repo name.

## Result

A submodule and its linked worktrees print the submodule's name. State and rows stored under `modules` are not read under the new name: an open branch reruns plan-verifier once, and its earlier deferred findings stay in the findings file but are no longer listed.

## Watch

-

## Back-out

Revert this change. Rows written under the submodule name keep it.
