---
type: "Change"
change_type: "fixed"
title: "Coder gate allows direct intra-repo mv with strict source and sensitive destination limits"
description: "coder_gate.py bash-hook allows a coder's direct intra-repo plain mv while keeping git mv blocked in git-discipline-gate and refusing external sources, indirect launchers, symlink escapes, .git targets, and sensitive destinations."
generated: {"by": "agy/gemini", "at": "2026-12-15T23:36:10-06:00"}
seq: 7
origin: "work-count"
kind: "fix"
components: ["script/coder-gate"]
evidence: ["work incident", "user ruling", "reproduction"]
watches: []
test: "tests/scripts/test_coder_gate_scope_make.py::MakeAndHookScopeTests.test_coder_intra_repo_mv_allowed_and_restricted"
queue: "759"
asked: "2026-12-16: the user chose Option A for #759 (coder-only plain mv within path and sensitive-destination limits; git mv stays blocked)."
---

## Change

Resolved the deadlock where `git-discipline-gate` refused `git mv` for coder subagents while `coder-gate` refused plain `mv`:

- `code/coder_gate.py` passes `allow_intra_repo_mv=True` to `lib/repo_file_writes.py` only for `coder` subagents (leaving `code-fork` and all other shell writes blocked) and updates the shell-write denial message so it no longer advises `git mv`.
- `lib/command_file_writes.py` handles `-T`/`--no-target-directory` and tracks `source_position` on `OperandWrite`.
- `lib/bash_ast_file_writes.py` tracks source operands (recomputing `source_name` after variable expansion), adds `resolve_parent_path` and `resolved_write_parent_target` so symlink leaf destinations are inspected alongside realpaths, and marks direct invocations (`direct=True` only when not invoked through launcher, container, directory-changing, or privilege wrappers).
- `lib/repo_file_writes.py` allows `mv` only when `direct` is true, both realpath and parent-resolved source exist strictly inside the work tree outside `.git`, neither realpath nor parent-resolved destination touches `.git` (including linked worktree `.git` files) or sensitive paths (`.env*` except safe suffixes, `.mcp.json`, `.claude/settings*.json`, `.git/hooks/*`), and any moved directory walks safely within an entry cap with no sensitive descendants or escaping symlinks.

User ruling (2026-12-16): approved Option A (coder-only plain intra-repo `mv` with strict source and sensitive-destination limits while keeping `git mv` blocked in `git-discipline-gate`).

## Evidence

Work incident where a coder subagent hit contradictory blocks between `git-discipline-gate` (`git mv`) and `coder-gate` (`mv`); reproduced with failing-first tests covering both allowed moves and bypass attempts.

## Result

Coder subagents can rename or relocate files and folders inside the work tree with direct `mv`, while `git mv`, `code-fork` writes, external/missing/wildcard/symlink-escape sources, indirect launchers, directory-changing wrappers, `.git` targets, and sensitive destinations remain denied.

## Watch

-

## Back-out

Revert the commit; `git-discipline-gate` and `settings.json` are unchanged.
