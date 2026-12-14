---
type: "Change"
change_type: "fixed"
title: "Coder gate inspects saved and same-call Python scratch scripts"
description: "coder_gate.py bash-hook inspects saved and same-call Python scratch scripts before launch and refuses repo writes while preserving read-only scratch scripts."
generated: {"by": "agy/gemini", "at": "2026-12-13T20:48:38-06:00"}
seq: 17
origin: "work-count"
kind: "fix"
components: ["script/coder-gate"]
evidence: ["census"]
watches: []
test: "tests/scripts/test_coder_gate_script_writes.py::CoderGateScriptWriteTests.test_the_bash_hook_inspects_saved_and_same_call_python_scratch_scripts"
asked: "2026-12-13: user selected queue item 239 to block scratch Python edit-script writes in coder-gate"
queue: "239"
---

## Change

`bash_ast_file_writes.ast_file_writes` now inspects Python script files executed by a coder (`python3 -I $S/ed.py`, `python3 < $S/ed.py`, or scripts written earlier in the same Bash command via `cat >`/`>>` heredoc, `tee` heredoc or `cat <<EOF | tee`, and `cp`/`mv`) using the existing `inline_python_writes.written_paths` detector. An in-order virtual file model tracks overwrites, appends, `rm`, conditional branches (`if`/`case`/`for`/`while`/`||`), unquoted heredoc variable expansion, `<<-` tab stripping, and unknown writers so inspection matches the launched source instead of reading stale disk or stale heredoc text. `repo_file_writes` skips pre-existing repo scripts (e.g., tests or project tools) so only external/scratch scripts are inspected; no new hook is added.

## Evidence

Work-log census of coder transcripts: about 24 runs of a scratchpad Python edit script wrote repo files without hitting the Write/Edit gates, plus a 2026-12-08 sighting.

## Result

Saved and same-call scratch Python edit scripts that open work-tree paths for writing are denied by `coder_gate.py bash-hook`; read-only scratch scripts, pre-existing repo scripts, and overwritten-to-read-only scripts remain allowed.

## Watch

`shell-write-deny` rows per week in `coder-gate.jsonl`.

## Back-out

Revert the commit; `settings.json` is unchanged.
