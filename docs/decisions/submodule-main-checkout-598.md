# agent-evals #598: Submodule checkout is a main checkout

- **Status**: Accepted
- **Ticket**: agent-evals #598
- **PR**: [agent-toolkit#3](https://github.com/bcorey85/agent-toolkit/pull/3)
- **Date**: 2026-12-13
- **Reversibility**: two-way door — one branch in one helper, no data or API change

## TL;DR

`main_checkout_dir` read a git submodule checkout as a bare repo, so the merge gate refused to run from `~/.claude` once that became the agent-toolkit submodule. It now asks git for the work tree of any common dir not named `.git` and returns it as the main checkout. `git worktree list` was the suggested source but names the wrong folder for a submodule.

## Problem

`main_checkout_dir` (`claude/.claude/scripts/lib/script_core.py`) took the parent of the git common dir when it was named `.git`, and otherwise treated the common dir as a bare repo. A submodule's common dir is `<super>/.git/modules/<name>`, so `~/dotfiles/agent-toolkit` came back as bare with its folder set to the modules dir.

`merge_gate.stop_on_untrusted_gate` compares that folder with its own top and stopped with "is a linked worktree". The git-discipline hook allows only the `~/.claude` copy of the gate, so no lane could land from a submodule install.

## Decision

When the common dir is not named `.git`, run `git rev-parse --show-toplevel` inside it. A submodule's common dir carries `core.worktree`, so git prints the submodule checkout, which becomes the main checkout with `is_bare` unset. A bare repo has no work tree, the call fails, and the old bare result stays.

The `.git` branch runs first and is unchanged, so normal clones and their linked worktrees never reach the new call. One end-to-end test runs the gate from a submodule main checkout and lands a lane (`tests/scripts/test_merge_gate.py`).

## Alternatives rejected

- **First entry of `git worktree list --porcelain`** — the ticket's suggestion. On git 2.56.1 its first entry for a submodule is the common dir (`.git/modules/agent-toolkit`), not the checkout, so it does not fix the bug.
- **Read `core.worktree` and resolve it by hand** — gives the same answer but repeats git's own path resolution (relative to the git dir) in our code.

## Assumptions

- Valid while git resolves `core.worktree` for `rev-parse --show-toplevel` run inside a git dir (checked on git 2.56.1).
- Valid while every bare repo we use (`git clone --bare`, the `git-bare-clone` `.bare` layout) sets `core.bare true` and no `core.worktree`.

## Watch out for

- `land_lane.py`, `gate_env.py`, `full_check_receipt.py` and `local_check.py` also now see the submodule checkout. Only the gate has a submodule test.
- `herdr-worktree` (dotfiles repo) has its own bare check that also refuses a submodule checkout. This change does not cover it.
- A common dir with `core.worktree` pointing at a missing folder falls back to bare, as before.
