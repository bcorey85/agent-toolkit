---
type: "Change"
change_type: "fixed"
title: "Quality check cap detects Bash-made file changes and non-git tree state"
description: "quality_check_cap.py detects Bash-made changes across non-git directories, referenced external or gitignored paths, and chained && writes in scope without exempting Bash."
generated: {"by": "agy/gemini", "at": "2026-12-15T23:35:31-06:00"}
seq: 6
origin: "session-report"
kind: "fix"
components: ["script/quality-check-cap"]
evidence: ["session", "user ruling", "reproduction"]
watches: []
test: "tests/scripts/test_quality_check_cap_bash_edits.py::QualityCheckCapBashEditsTest.test_bash_made_changes_and_non_git_tree_state_allow_rerun"
queue: "755"
---

## Change

Added `lib/check_tree_state.py` and wired it into `gates/quality_check_cap.py` so check reruns after Bash-made edits are detected from actual file state rather than exempting Bash commands:

- Outside a git repository, `dir_state_hash` computes a bounded content and metadata fingerprint over the working tree (skipping caches, build outputs, and non-regular files such as FIFOs/sockets so hashing never blocks).
- For checks that reference paths outside the repo or gitignored paths (via leading `NAME=value` assignments or arguments), `check_state_hash` folds those paths' hashes into the recorded run fingerprint.
- For compound commands where a preceding statement joined by `&&` writes a file in the check's scope (repo tree excluding `.git` and gitignored files unless explicitly referenced, non-git working directory, or referenced external path), `check_pre_tool_use` allows the dependent check while still blocking unrelated writes, `;`/newline chains, and earlier unedited checks.
- Exposes `start` offsets and `resolved_write_target` in `lib/bash_ast_file_writes.py` so write-to-statement matching uses converted character offsets.

User ruling (2026-12-16): approved fixing the Bash-edit cap miss strictly by tree/file state fingerprinting and in-scope `&&` write detection without broadly exempting Bash. Verification followed the 2026-12-16 orchestrator standing ruling for non-Claude lanes (native implementation, two-pass independent review, full lint, capped local suite, and GitHub CI on the pushed head).

## Evidence

Session report of `quality-check-cap` refusing test reruns after Bash-made edits in scratch folders and chained `&&` writes; reproduced with failing-first regression cases.

## Result

Test reruns after Bash-made edits to repo files, non-git scratch trees, referenced external paths, and chained `&&` writes in scope are allowed, while unchanged reruns and writes to `.git`, gitignored, or unrelated paths remain blocked.

## Watch

-

## Back-out

Revert the commit; `lib/check_tree_state.py` has no other callers and `settings.json` is unchanged.
