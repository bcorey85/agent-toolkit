---
type: "Change"
change_type: "changed"
title: "Split coder_gate.py by subject and judge a shell write by the work tree that holds it"
description: "coder_gate.py goes from 887 to 401 lines in four modules by subject, and a coder's shell write into another work tree than the hook's cwd is now denied."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T17:28:03-06:00"}
seq: 8
origin: "session-report"
kind: "fix"
components: ["script/coder-gate"]
evidence: ["replay of 10304 local Bash calls"]
watches: []
test: "tests/scripts/test_coder_gate_script_writes.py::CoderGateScriptWriteTests.test_a_write_into_another_work_tree_is_reported_by_its_absolute_path"
asked: "2026-12-22T17:28:03-06:00: the user said to work through every open non-bench queue item"
queue: "955"
---

## Change

`code/coder_gate.py` keeps the verbs, the lock, both hooks and the log. The state file and session pointer move to `lib/coder_gate_state.py`, running the commands to `code/coder_gate_run.py`, and what a `set --phase` gate derives to `code/coder_gate_phase.py`. Deleted: `run_commands_restoring`, `sort_failures`, the re-exports only tests read, and the unused defaults.

`code/plan_edit.py` reads `phase.json` through `code_run_folder.phase_binding` with the torn-file line off, so its output is unchanged.

`lib/repo_file_writes.py` judges each shell write against the work tree that holds its target, not only the cwd's. Work trees under the temp dirs and `~/dev/evals` are left out unless they are the cwd's own (ruled by loga, 2026-12-22). A Python script's write into the work tree that holds the script is left out. Every Python script is read, so its write into another judged work tree is reported.

Follow-ups: a denial from a gate with explicit commands says the stored commands run again; a listed `npx eslint <folder>` is narrowed to the changed files; `.githooks/change-file-check` prints `--root`.

No test was deleted. Tests that patched a moved function or constant patch it on its new module.

## Evidence

Coders edited toolkit files with scratch Python scripts, which skips the Write and Edit hooks. Each script form was run through the real gate. In 494 local coder runs over 9 days, 39 calls ran a Python scratch script that writes; 37 used a computed path and none of those was denied.

Known limits, all still allowed:

- Python with a computed path: `ROOT / rel`, `os.path.join`, an f-string, a loop, argv, `shutil`, `os.replace`, a subprocess. Following them was ruled out: it grows an interpreter, and the next shape gets past it.
- `sed -i` on a glob, or behind `xargs`, `find -exec`, a `for` loop or `bash -c`.
- node, ruby, awk, `perl -e`, a bash script file, `dd`, `truncate`, `rsync`, `ln -sf`, `patch`, `git apply`.
- `mv` of one tracked file over another.

## Result

Replay of 10304 real coder and code-fork Bash calls: 8 verdicts change, all allow to deny. Each is a scratch script that edits a tracked file of another worktree. 12 scripted gate runs give the same output, exit codes, stored state and log rows, apart from the reworded denial and one traceback that names the new module.

Re-run on the final code after the review fixes: the same 8 changes and the same 12 outputs.

Close-pass list of #915, checked on this tree: (1) the `run_commands_restoring` pass-through and (3) the repeated lazy-import comment are fixed here. Still open: (2) `StepContext.backup_folder` has one reader; (4) `settle_backup` deletes copies only when no saved file differs, so one a formatter changed is kept and `name_left_backups` prints it on every later run; (5) `fork_review_transcript.read_end_result` counts a flagged check that ran in the background as one that started nothing; (6) the concentration gate still asks for `/refactor simplify` on `lib`.

Use of `lib/failed_test_rerun.py` in the work logs: 0 runs can be counted. The logs end on 2026-12-18 and the rerun landed on 2026-12-21, and a log row does not mark a narrowed run. What the logs do show, over 1,062 work rows since 2026-10-19: 81 second or later runs that were denied again or hit the cap took 3,285 s in all, about 41 s each. That is the most a rerun could have saved. Nothing is cut.

## Watch

A coder that is denied a legitimate shell write into another repo.

## Back-out

Revert the commit; `settings.json` is unchanged.
