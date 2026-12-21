---
type: "Change"
change_type: "fixed"
title: "Coder gate passes --force-exclude to ruff check on explicit paths"
description: "gate_commands.py adds --force-exclude when building ruff check with explicit {files:.py} paths so repo exclusion rules apply to generated migrations."
generated: {"by": "antigravity/gemini-neon-medium", "at": "2026-12-20T23:59:54-06:00"}
seq: 12
origin: "hillclimb"
kind: "fix"
components: ["script/gate-commands"]
evidence: ["hillclimb"]
watches: []
test: "tests/scripts/test_gate_commands.py::CoderTestFilesTest.test_derived_ruff_gate_command_honors_repo_exclude_on_explicit_paths"
queue: "877"
---

## Change

`gate_commands.py` emits `<ruff_command> --force-exclude {files:.py}` for derived Python lint gate commands, matching `format_files.py`. Whole-repo `check_discovery.py` stays unchanged.

## Evidence

Two hillclimb handbacks failed on excluded generated Django migrations because `ruff check` ignores config `exclude` for explicitly passed paths without `--force-exclude`.

## Result

Generated files under a repo's ruff `exclude` report no findings in the coder gate while included Python files remain checked.

## Watch

-

## Back-out

Remove `--force-exclude` from `gate_commands.py`.
