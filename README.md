# Agent toolkit

Claude Code tools, agents, skills and gates, with Pi and Antigravity adapters.

Pinned in `bcorey85/dotfiles` as the `agent-toolkit/` git submodule so one `git pull` updates both. `agent-evals` remains a separate repository; no queue, work logs, benchmarks or evaluation tooling were imported from it.

## Baseline

- Extracted from `bcorey85/dotfiles` through `bbdbe1d13` (initial path-filtered history tip `e7b6db8c` from `5ecb13871`, synced through `8a659997e`, and cut over at `bbdbe1d13` including `#128`, `#131`, `#133`–`#138`, plus `docs/changes/`).
- `claude/`, `pi/`, `gemini/` and `scripts/` retain their Stow layout. Machine trust, provider models, keybindings, themes and the local security-level marker stay outside git. No runtime sessions or installed extensions are tracked.
- `tests/` contains the toolkit checks, not the host desktop and shell suites. `bash tests/run.sh` runs lint and tests. CI splits the same suite into six parts plus macOS CLI checks and verifies every test file ran once.
- `.github/workflows/toolkit-release.yml` tags the first tested `master` tip of each UTC week (`toolkit-YYYY-Www`) after a `workflow_dispatch` run of `script-tests` succeeds on `master`.

## Submodule workflow

`dotfiles/install/stow` sets `submodule.recurse=true`, `pull.rebase=false`, and `pull.ff=only` locally in `~/dotfiles` and configures the `pi-settings` git filter on the `agent-toolkit` submodule so plain `git pull` updates both forward and back cleanly even when global `pull.rebase=true` is enabled.
