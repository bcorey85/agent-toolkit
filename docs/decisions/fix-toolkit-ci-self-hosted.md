# agent-evals#664: Script tests on a self-hosted runner, macOS weekly

- **Status**: Accepted
- **Ticket**: agent-evals#664
- **PR**: [agent-toolkit#23](https://github.com/bcorey85/agent-toolkit/pull/23)
- **Date**: 2026-12-14
- **Reversibility**: two-way door — changing `runs-on` back and moving the macOS job into the gate brings back the hosted setup.

## TL;DR

The per-push `script-tests` run now uses the self-hosted runner labelled `agent-toolkit` on the user's desktop, not GitHub-hosted Ubuntu. The macOS check moved out of the gate into `macos-tests.yml`, which runs weekly and on dispatch. This means a push never waits on paid macOS minutes.

## Problem

On 2026-12-14 the `macos` job sat queued for 15 minutes and was cancelled with no steps run. That happened twice on PR #22 and once on #648's PR. The `script-tests` gate required `macos` to succeed, so PRs whose Linux parts all passed could not land. The likely cause is the Actions minute budget, since macOS minutes cost about 10 times Linux minutes. That cause was not confirmed.

## Decision

The `part` matrix and the `script-tests` gate in `.github/workflows/script-tests.yml` run on `[self-hosted, agent-toolkit]`. They copy agent-evals' `suite.yml` setup:
- a throwaway `HOME` under `RUNNER_TEMP`
- a venv made from the desktop's `python3.12` in place of setup-python
- no sudo: the job checks that rg, zsh, stow and cc exist, and puts the pinned tree-sitter CLI under `RUNNER_TEMP`

`TREE_SITTER_PARSER_DIR` points bash_ast at the pinned grammar build. Without it, `bash_grammar_path` resolves home through `pwd` and would read pacman's grammar instead. The macOS job moved unchanged to `.github/workflows/macos-tests.yml`, which runs on `schedule` (Mondays) and `workflow_dispatch`. The gate now needs only `part`.

## Alternatives rejected

- **Keep macOS in the same workflow behind an `if:` on the event** — a scheduled run would then start the six self-hosted parts too, and the gate would need skip logic. A separate file keeps the gate's needs simple.
- **Keep GitHub-hosted Ubuntu and drop only macOS** — Linux minutes come from the same budget, and agent-evals already runs on this desktop.

## Assumptions

- Valid while one runner registered as `agent-toolkit` is online. With no runner, every push's check queues forever and no PR can land.
- Valid while the repo's workflows run only on `push` and `workflow_dispatch`. The repo is public, so fork-PR approval settings decide whether a fork's workflow can reach the desktop.
- Revisit if the 6 parts running one at a time on the single runner (each under 5 minutes) make waits too long. Registering a second runner would let parts run side by side.

## Watch out for

- macOS breakage now shows up up to a week late, as a red `macos-tests` run outside any PR.
- The schedule runs only from the default branch, so the weekly check starts once this lands on master.
- The jobs set no `timeout-minutes`. A hung test holds the single runner for GitHub's 6-hour default.
- The runner install (`~/actions-runner-agent-toolkit` and its systemd user unit) lives outside the repo.
