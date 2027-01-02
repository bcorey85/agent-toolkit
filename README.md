# Agent toolkit

Agents, skills, hooks and gates that turn a ticket into verified, review-clean code with Claude Code, plus thin
adapters for Pi and Antigravity (`agy`). The deterministic parts are plain Python and shell CLIs, so the same gates
run under every harness.

It is built and measured as one system: a change to an agent, skill or rule ships with evidence that it changes
behavior, and parts that stop earning their cost get cut. [How the toolkit evolves](#how-the-toolkit-evolves)
covers that loop.

## What is in it

| Folder     | Stowed to                        | Holds                                                                     |
| ---------- | -------------------------------- | ------------------------------------------------------------------------- |
| `claude/`  | `~/.claude/`                     | Agents, skills, hooks, rules, `settings.json` and the gate scripts        |
| `pi/`      | `~/.pi/`                         | Pi extensions, settings and system prompt addendum                        |
| `gemini/`  | `~/.gemini/`                     | Antigravity config, its security hook adapter and statusline              |
| `scripts/` | `~/.local/bin/`                  | `waiting-stops`, `lane-status`, `agent-cost`, `agy-settings-fold` |
| `tests/`   | not stowed                       | The toolkit suite and lint: `bash tests/run.sh`                           |
| `docs/`    | not stowed                       | Change notes, script rules, and the evaluation and improvement-loop pages |

Only authored config is tracked. Sessions, credentials, logs, installed binaries and other runtime files stay
untracked in place, so a stowed folder is safe to use as the live `~/.claude` or `~/.pi`.

## Install

**With dotfiles (the usual way).** `bcorey85/dotfiles` pins this repo as its `agent-toolkit/` submodule, and its
`install/stow` links the four packages:

```sh
git clone --recurse-submodules https://github.com/bcorey85/dotfiles.git ~/dotfiles && ~/dotfiles/install/stow
```

`install/stow` also sets `submodule.recurse=true`, `pull.rebase=false` and `pull.ff=only` in `~/dotfiles`, so a plain
`git pull` there updates both repos, even with a global `pull.rebase=true`.

**On its own.** Clone it and stow the packages you use. Move an existing `~/.claude` aside first: stow will not
replace a real directory.

```sh
git clone https://github.com/bcorey85/agent-toolkit.git ~/agent-toolkit
stow -d ~/agent-toolkit -t ~ claude scripts   # add pi and gemini if you use them
```

The gates need Python 3.12, `ripgrep`, `jq`, `git` and the `gh` CLI. The bash safety gate parses commands with
`tree-sitter` and `tree-sitter-bash`.

## Updating

`master` moves often. Releases are semver tags, `vMAJOR.MINOR.PATCH`, cut on demand from a `master` commit whose full
suite passed, each with a GitHub Release. The release reads the change notes added under `docs/changes/notes` since the
newest `v*` tag and picks the level from them: any new change note with `breaking: true` is a major release; otherwise any
added, changed, deprecated or removed note, or a note whose `kind` is not `fix` or `procedure-rule`, is a minor release;
otherwise it is a patch release. The `bump` input defaults to `auto`; a level you give can only raise the computed one, and a lower one is refused. A tip
with no new change note is not released. The Release notes list the note titles under Added, Changed, Deprecated,
Removed, Fixed and Security, in that order. Set `breaking: true` for a removed or renamed skill, command or agent, or a
new required install or config step. dotfiles pins a release, so `git pull` in `~/dotfiles` moves you to the pinned
tag, not to the newest `master` commit. Standalone, `git pull` follows `master`; check out a tag to stay on a release.
Old `toolkit-YYYY-Www` tags stay but are no longer releases.

## Telemetry: off by default

Except for the security gates' block log and the workflow rows named below, nothing in this toolkit records anything until you opt in:

- **Toolkit logs:** agent use, skill use, escapes, finding text, scans, gate blocks, `spec_run`, `review_metrics` and `review_scope` rows in `~/.claude/*.jsonl`. They are written only when `CLAUDE_TOOLKIT_TELEMETRY=1` is set and never leave your machine.

Off, the toolkit works the same: gates, reviews and their output still run.
The deferred-findings queue (`review_finding` and `review_run` rows in `~/.claude/review-findings.jsonl`) is workflow state, not telemetry, so it is always written. The `reflect_run`, `reflect_finding` and `reflect_class` rows that `/reflect` adds to the same file are always written too; their finding text, the reason for a violation's failure class and a proposed class name are stored only with the switch on. The security gates ignore this switch and always log their blocks.

To opt in on your own machine: add `export CLAUDE_TOOLKIT_TELEMETRY=1` to `~/.zshrc.local`, which stays out of git. Remove it to opt out.

## Ticket lifecycle, end to end

```
/triage → /eng-spec → /clear → /code (per phase: walk the change → go, which commits)
        → /close-branch → read diff → go, which commits and pushes → PR → /adr <plan folder>
```

Small work skips the spec: `/triage` routes XS–M tickets directly to `/code`.
A bug with an unknown cause goes to `/debug` first, then back to `/triage`.

### 1. `/triage <TICKET>` — size and route

Read-only. It pulls the ticket (`/pull-ticket`), bounds the surface in 8 tool
calls or fewer, and prints an LoE bucket (XS–XL or `?`) plus the route:
`/eng-spec` with a depth (STANDARD or DEEP), `/code`, or `/debug`. It never
designs. If no ticket exists for L/XL work, it offers `/create-ticket`.

### 2. `/eng-spec <TICKET>` — plan, never implement

Create the branch first (`TICKET-NUM-desc`). `/commit` refuses to run on
master. All artifacts persist in `docs/plans/<slug>/`.

| Phase       | What happens                                                                                               | Agents                                                                           | Artifact                            |
| ----------- | ---------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------- | ----------------------------------- |
| 1 Ticket    | Resolve the input                                                                                          | —                                                                                | `00-ticket.md`                      |
| 2 Research  | Two agents read the ticket side by side. One maps the code it will touch, one lists what stands twice there | `spec-research`, `doubles-finder`                                                | `02-research.md`                    |
| 3 Scope     | Pick the depth: GO-LEAN, STANDARD, or DEEP                                                                 | —                                                                                | —                                   |
| 4 Explore   | Architect explores. No design yet                                                                          | `architect`                                                                      | —                                   |
| 5 Interview | A short conversation about what the feature should be and where it could go. None when nothing you know could change it | — | `03-decisions.md` |
| 5a Breakdown | One page: one home for each rule, value, list, message, state and name, and the build order. A second agent first looks for what the code already has for each new item. Open it with herdr `prefix j`, then `b`, to edit or approve; the plan, the build and the reviews are held to it | `architect`, `closest-piece-finder` | `breakdown.md` |
| 5b Decisions | Every other decision is settled and logged; approvals wait for phase 7 | — | `03-decisions.md` |
| 6 Finalize  | The architect writes the plan file once; the session makes every later edit. Planning checks. Acceptance criteria | `architect`, `spec-criteria`                                                     | `spec.md`, `acceptance-criteria.md` |
| 6.5 Review  | Fresh-eyes plan review. Round 1 has a second reader for dead code and copied rules. STANDARD 1, DEEP 2     | `plan-reviewer`, `general-purpose`                                               | repairs to `spec.md`                |
| 7 Handoff | Ask you once, if anything is yours to rule, and show the settled decisions that would cost most if wrong. Then print the `/code` command | — | — |

GO-LEAN skips phases 4 to 5b. Research always runs before design.

### 3. `/clear`, then `/code docs/plans/<slug>/spec.md` — one phase at a time, in one session

Each phase runs this sequence:

1. The main session builds the phase and writes its tests. It stays the builder for the next phases.
2. It reads its own diff as the next maintainer. When the plan has a `breakdown.md`, one `phase-look-reviewer`
   then holds the phase's app code to that page; the session mends what stands twice, adds to the page what it
   lacks, and the stop names both. Then the session runs the repo's own tests, lint and type checks for what it
   changed. `/close-branch` reviews the whole branch with `bug-reviewer`, `smell-reviewer`, `copy-reviewer` (copies in app code),
   `domain-language-reviewer` (every name and word) and `plan-verifier`, and with `docs-reviewer` when it applies. The
   bug, docs, smell and test reviewers are each built from one shared core
   (`skills/_shared/reviewer/core.md`) and its duty pack (`skills/_shared/reviewer/packs/`) by
   `scripts/tools/build_prompts.py`. The script first fills each shared rule, `skills/_shared/rules/<name>.md`, into
   every prompt that marks it with `<!-- name -->...<!-- /name -->`. Edit the core, the pack or the shared rule and run
   the script, never a reviewer agent or a filled passage. The rest of `agents/coder.md` is edited by hand.
3. The repo's change-file check, when it has one.
4. It checks off the phase and reports what is not handled yet. Safe planned gaps have one `TODO:` at the decision,
   unless the repo forbids it. The change that handles the case removes the comment. None survive close.
5. After checks it posts a short walk as notes in hunk, in reading order. Close does the same for the whole branch.
   Read the diff and leave your remarks in hunk. The stop page opens with why the phase was needed, what was done with `file:line`, and where it fits in the ticket; your checks by hand and your choices come last, after the next phase's problem. The close page has the same order.

At every phase stop run the human checks, then say **go**: it commits the phase and starts the next. You can also commit
yourself, then say go. To resume after `/clear`, use `/code resume <plan>`.

#### Which branch needs me?

Run `waiting-stops` between reviews. It lists the oldest wait first, with the checkout to open in hunk.
For `Close hold`, read the question in the session. For `Close`, read the close page before approving the
commit and the listed cleanup. If the list changes, the builder asks again.
`AGE` is time since the stop file was written. `CODE±` counts feature lines added and deleted across the branch;
`ASKS` counts questions for you, not checks or uncertainties. `?` means unknown. Read the full stop before deciding.

It looks under `~/dev` and in the current repository, except `~/dev/evals`. It stops at each repository and
includes its linked worktrees, even in a bare layout. Pass other search roots instead, e.g. `waiting-stops ~/src`.
Unrelated checkouts nested inside a repository or behind directory symlinks need an explicit root.

The list only reads. Each checkout keeps its latest phase and close stops separately. Your reply ends a
wait: the builder then runs `waiting-stops --answered`. A refusal can end a wait without approving anything.
A commit, `/clear` or a day away does not answer it. A missed update can leave a stale row.

The builder lists each stop with `waiting-stops --wait`, which checks the page, keeps its facts in a `.json` file beside
it and copies it to `stops/` in the run folder. herdr `prefix j`, then `j`, opens the last stop or close page, and `e` the folder of
earlier ones. The questions under Worth learning come from your own log: `learning_log.py quiz` asks each one that is due.

`Unmarked` counts stops that were never listed and names the branches checked out now. These may predate the
command. They are neither confirmed waits nor errors. A broken mark, branch mismatch or unreadable file still
appears separately and returns exit 1.

`/commit` drafts the message from the staged diff, scans for secrets and commits.
It pushes only when you say push, and never stages. A branch is pushed once, at the close. Push and `gh pr create` do not check review credit;
`merge_gate.py` still checks it before a lane lands. The push gate's other rules still apply. It blocks a `git push` that the gate can place and that sends the checked-out branch while that
branch holds an unruled phase ask, unless the open batch holds a user-only ask (a note instead); `gh pr create` and
a push after a `switch` or HEAD-moving `checkout` earlier in the same command and folder are not checked for asks. A lone plain
`git push` of one branch whose commits, none a merge, each change only notes paths passes.

### 4. Closing phase — after the last `/code` phase

`/close-branch` runs the whole closing pass once, in the main session: scripts and the reviewers at the same time on one frozen
tree, one batch of fixes, a fresh review of those fixes, then the criteria check, then the tests, lint and types of the
changed parts once, credit, a walk through the change and the findings list.

Walk the stops and check what the last message leaves to a person. After approval, `/close-branch` writes an ADR only when the plan's ADR line or the repo's `ADR default` setting says yes, runs guarded deletion of the plan folder, and saves local done. User close does not wait for CI or review credit; push and PR creation are separate. Autonomous lanes still wait for CI and credit and tick before cleanup.

### After merge

If a defect got past the gates, log it with `/escape`.

## How the toolkit evolves

The toolkit is the product of a second loop, run from a private companion repo, `agent-evals`:

```
signals ──→ triage ──→ queue ──→ proof ──→ lane ──→ land ──→ measure
   ↑                                                          │
   └───────────── keep, revert, or cut ───────────────────────┘
```

- **Signals** come from telemetry of real ticket work, escapes (defects that got past a gate), session reads and
  outside research. Real work logs are the primary evidence; sessions that work on the toolkit itself never count.
- **Proof** depends on the kind of change. A script fix needs a test that fails before and passes after. A new or
  reworded rule goes through the rule meter: the same task with the rule on and off, and it stays only if it changes
  behavior. A change to agent judgment needs a bench: a sealed, pre-registered A/B on purpose-built repos.
- **Lanes** build each change with this toolkit's own workflow, `/eng-spec`, `/code` and `/close-branch`, in a
  worktree, and `merge_gate.py` lands them once the checks and CI pass.
- **Measure:** a change that names a number to check at work gets a watch that reads `BETTER`, `WORSE` or
  `NO CHANGE` against the weeks before. `WORSE` or `NO CHANGE` means a revert or a written reason to keep it.

Deletion counts as progress. On each model generation, any non-safety rule or skill that no longer beats the raw
model is cut.

The evidence stays in `agent-evals`. This repo gets the rule, without bench names or rates in the prompt text, and one
change note per behavior change in [docs/changes/notes/](docs/changes/notes/). More detail:

- [docs/improvement-loop.md](docs/improvement-loop.md): the loop step by step, and who decides what
- [docs/agent-evals.md](docs/agent-evals.md): the evaluation method and what it found about each agent

## Working on the toolkit

- `bash tests/run.sh` runs lint and the full suite. CI runs the same suite in six parts.
- Every behavior change carries a change note in `docs/changes/notes/`; the change-file check
  (`.githooks/change-file-check`, also run by `merge_gate.py`) refuses a toolkit change without one.
- Script rules: [docs/toolkit-script-rules.md](docs/toolkit-script-rules.md). Anchored prompt files:
  [docs/rule-anchors.md](docs/rule-anchors.md).
