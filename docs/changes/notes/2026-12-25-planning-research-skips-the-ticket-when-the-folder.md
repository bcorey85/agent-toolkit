---
type: "Change"
change_type: "fixed"
title: "Planning research skips the ticket when the folder is given as a full path"
description: "goal_blind_research.py names the excluded folders from the repo root, because a full path in the search pattern excludes nothing."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T12:59:03-06:00"}
seq: 19
origin: "session-report"
kind: "fix"
components: ["script/goal-blind-research", "skill/eng-spec"]
evidence: ["real run"]
watches: []
test: "tests/scripts/test_goal_blind_research.py::test_an_absolute_task_folder_is_excluded_from_the_repo_root"
---

## Change

The research step of `/eng-spec` must not see the ticket, so `goal_blind_research.py` gives the researcher a search pattern that leaves out the task folder. The script copied the folder as the session gave it. A full path in that pattern excludes nothing: `rg` matches it from the folder it runs in. The script now writes the task folder and the source ticket's folder from the repo root. A folder outside the repo stays as given.

## Evidence

real run: a planning run on 2026-12-25 gave the full path, and its researcher reported that the pattern did not match and that the ticket's file showed up in a listing. In that repo six of seven planning runs gave a full path. One researcher's search returned a line from a file of its own plan folder.

## Result

Tried with `rg` on a small folder: the full path left the ticket in the results of a search of `.` and of the full path; the path from the repo root removed it from both. The script's seven tests pass, one of them new.

## Watch

-

## Back-out

Revert the commit.
