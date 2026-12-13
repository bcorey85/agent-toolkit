# Agent toolkit

Claude Code tools, agents, skills and gates, with Pi and Antigravity adapters.

**Staging only.** Dotfiles is still the source of truth. Keep editing there until the cutover. Do not stow this checkout over a live installation. `agent-evals` remains a separate repository; no queue, work logs, benchmarks or evaluation tooling were imported from it.

## Baseline

- Source: `bcorey85/dotfiles` synced through `8a659997eae5daeb5048419e952fc6d7b211702c` (initial path-filtered history tip `e7b6db8c` from `5ecb13871b6db0000e9f93c8adf4c330828b543f`, plus the `5ecb13871..8a659997e` delta including `#136`, `#584`, and `#519`).
- `e7b6db8c` is the path-filtered history tip. `b42a8251` adds the matching lane-status launcher, its tests and local ignore rules. The 789 imported paths match the source tree by file mode and object ID. Commit IDs differ from dotfiles.
- `claude/`, `pi/`, `gemini/` and `scripts/` retain their Stow layout. Machine trust, provider models, keybindings, themes and the local security-level marker stay outside this import. The host still owns installation and personal settings. No runtime sessions or installed extensions are copied from home.
- The test suite also checks three OpenCode agent ports, the Zsh entry point for the agent memory cap, the systemd test slice and formatter exclusions. Those six files are snapshots from the same pin, not instructions to install a second shell or desktop configuration. Host integration stays in dotfiles.
- `tests/` contains the toolkit checks, not the host desktop and shell suites. `bash tests/run.sh` runs lint and tests. CI splits the same suite into six parts and checks coverage of the test files.
- The weekly release workflow is copied, not activated for this staging branch. It requires a successful manual script-tests run on the default `master` tip. Do not publish tags from staging.

## Rehearsal and cutover constraints

A synthetic parent repository pinned the private SSH submodule at `agent-toolkit/`. A recursive clone and GNU Stow into an empty home linked Claude, Pi and Antigravity. The rehearsal verified the checked-out commit, clean parent status and link targets after each plain `git pull`, forward and back. It did not replace a live installation or exercise model calls.

Set `submodule.recurse=true`, `pull.rebase=false` and `pull.ff=only` **locally in the parent checkout** for that workflow. With global pull rebase enabled, reverting the parent pin replayed submodule commits instead of checking out the pinned tree. Fast-forward-only pulls stop on divergent parent work; they do not overwrite local commits. A new checkout needs access to the private repo and initial submodule setup before recursion works.

Before switching the live install, reconcile new dotfiles commits and outstanding branches, preserve host-specific files and the Pi device-ID filter, and check paths used by the host installers, release tooling, change records and external evaluation tools. Test an existing installation as well as a fresh home. Dotfiles is public: an unauthenticated clone must not depend on private submodule access for unrelated packages.
