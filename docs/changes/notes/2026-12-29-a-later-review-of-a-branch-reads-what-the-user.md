---
type: "Change"
change_type: "fixed"
title: "A later review of a branch reads what the user already ruled"
description: "A new review of a branch, and its close, read what the user ruled or asked for in earlier runs on that branch, so nothing is asked twice and a wanted change is not undone."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-29T23:22:53-06:00"}
seq: 16
origin: "session-report"
kind: "fix"
components: ["skill/review", "skill/review-run", "skill/cc", "skill/close-branch", "skill/hillclimb", "shared/review-loop", "script/phase-rulings"]
evidence: ["session-report"]
watches: []
test: "tests/scripts/test_phase_rulings.py::PhaseRulingsTests.test_a_list_with_no_task_holds_the_rulings_of_the_checked_out_branch"
unmeasured: "No session has run on the new texts and the rule meter did not run. A reviewer walked eight cases on paper, twice."
searched: {"by": "a general-purpose subagent that did not write the texts", "others": ["skills/close-branch/SKILL.md joined: it asked again and could cull a test the user asked for", "skills/cc/SKILL.md joined: a comment did not say that it is the user's", "skills/review/SKILL.md joined: a run could not tell the user's words from the session's", "orchestration.md stays: a relayed ruling is recorded with its task and now carries its branch too", "skills/code/SKILL.md stays: it records with a task, and the branch goes with the row"]}
queue: "1123"
---

## Change

- `phase_rulings.py` stores the branch of each ruling. `list` without `--task` shows every row of the checked-out branch. On `main`, on `master` and on a detached HEAD it shows only the rows recorded at the commit that is checked out. `verify`, and `list` with a task, answer as before.
- The review loop puts those rows in the notes of every reviewer and fixer. A finding the user already ruled on takes that ruling. A fix that would undo what the user asked for, a test too, is skipped with the ruling as its reason. A new failure at the same place is its own finding, also when its title is nearly the same, and what the user asks for now beats an older ruling.
- The loop records the user's answers and requests before it acts, also when a changed tree then stops the resume. A stop saves its branch, and a resume on another branch records nothing and asks for a fresh review. `/review` and `/cc` mark the user's own words, so a session's ruling is never stored as the user's.
- `/close-branch` does the same.
- `/hillclimb`, and sentences beside the changed ones, say the same in fewer words, to stay under the word limit of the rule texts.

## Evidence

Issue #1123: in four review runs of one branch, a later run asked again what the user had answered and took back a change they had asked for. The answers were kept only in the state file of the run that asked.

## Result

Tried in throwaway repos: a row recorded with a task on one branch is listed there without a task and not on the next branch; on `main` it is listed until the next commit.

## Watch

A branch name that is used again shows the rulings of its first use, and a long-lived branch with another name than `main` or `master` keeps its rulings. A "leave it" said after a finished `/cc` run is not recorded. A comment left for `/cc` on one branch and read on another becomes a ruling of the other branch. An answer recorded before this change has no branch, so only `list --task` shows it, and an ask that waited on it is asked again.

## Back-out

Revert the commit. The extra `branch` key in old rows harms nothing.
