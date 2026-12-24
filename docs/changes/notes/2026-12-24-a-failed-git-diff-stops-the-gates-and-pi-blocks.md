---
type: "Change"
change_type: "fixed"
title: "A failed git diff stops the gates, and Pi blocks file output in plan mode"
description: "A failed git diff stops the gates with an error, Pi blocks file output in plan mode, and Pi restores checkpoints."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T08:26:52-06:00"}
seq: 3
origin: "user"
kind: "fix"
components: ["script/script-utils", "script/coder-gate", "script/full-check", "script/land-lane", "script/pi-extensions"]
evidence: ["reproduction"]
watches: []
asked: "2026-12-24T10:19-06:00: the user ruled, relayed by the sessions Pulled intake and zeri, that this branch may land over the HOLD on script/coder-gate (finding of 2026-11-22) once its close and CI pass"
test: "tests/scripts/test_script_utils.py::ChangedFilesTest.test_changed_files_with_a_mistyped_base_raises_instead_of_listing_nothing"
---

## Change

- `changed_files` raises when git fails. The coder gate then blocks or keeps each failed check as a failure, and the full check stops with exit 2 on a mistyped `--base`. A repo with no commit works as before.
- `land_lane.py` prints why the CI watch on master was skipped.
- Cutting a deleted test file from a check command keeps a blank between the words around it, and keeps an escaped blank.
- A TypeScript forwarder that another file imports is flagged, because import lines no longer count as uses.
- The transcript readers share one list of agy write tools.
- Pi plan mode blocks `find` options that delete, run or write, and `curl` options that write a file. It also blocks a harmless command that only names them, such as `rg "curl -o"`, `find -name "-delete"` or `curl -o -`, as the older patterns do.
- Pi lets the env templates through that the Claude hooks let through, such as `.env.example`. The folder above the file and the real file behind a link must still pass every protected path rule.
- Pi keeps a checkpoint for each prompt, so a fork can offer to restore it, and reports a restore that fails. The restore applies the saved changes on top of later edits.
- The opencode reviewer does the checks it left to agents that opencode does not have.
- `tests/run.sh` runs the two Pi security tests when Pi is installed, and the Pi checkpoint test wherever `node` loads TypeScript. It prints a skip line for each that it does not run.

## Evidence

A whole-repo `/reflect` audit.

## Result

With `git diff` forced to fail, no hook path allowed a write or lost a failure. The two Pi security tests and the Pi checkpoint test pass. The Pi restore was not run in a live session.

## Watch

-

## Back-out

Revert the commit.
