---
type: "Change"
change_type: "fixed"
title: "A bare /code finds the plan on a branch named by issue number"
description: "With no argument, the plan lookup takes the one docs/plans folder the branch added when no folder carries the branch's name."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T00:12:42-06:00"}
seq: 2
origin: "session-report"
kind: "fix"
components: ["script/resolve-task-dir", "skill/code", "skill/close-branch"]
evidence: ["real run"]
watches: []
test: ""
---

## Change

`scripts/tools/resolve-task-dir.sh`, with no argument on a branch without a ticket key such as `12-foo`: when no folder carries the branch's name, it takes the `docs/plans` folder that the branch added since its base. Untracked folders count. Two such folders are both printed with exit 3, so the caller stops. A folder the base already holds never counts. Branches with a key such as `ABC-12-foo` resolve as before.

## Evidence

real run: on a branch named by its GitHub issue number, with its plan in a folder of another name, a bare `/code` got exit 4 and the close asked for the folder.

## Result

- On that branch, read only, the script now prints the folder and exits 0.
- In small repos: one folder, committed or untracked, is found; two stop with exit 3; none, or only a file added to a folder of the base, exits 4.
- The existing tests of the script and of its callers pass. No new test: the fault stopped a run and lost nothing.
- Limit: on a branch stacked on another, with no open pull request to name its base, the parent branch's plan folder counts as added too. The close still asks for the exact folder before it deletes one.

## Watch

-

## Back-out

Revert the commit.
