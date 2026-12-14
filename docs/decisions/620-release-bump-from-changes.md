# agent-evals#620: Release level and notes from change files

- **Status**: Accepted
- **Ticket**: agent-evals#620
- **PR**: [agent-toolkit#8](https://github.com/bcorey85/agent-toolkit/pull/8)
- **Date**: 2026-12-13
- **Reversibility**: two-way door — reverting the workflow restores the hand-picked bump; tags and Releases stay.

## TL;DR

The toolkit release now computes its semver level from the change files added under `docs/changes/notes` since the newest `v*` tag, and writes the Release body from their titles. The job lists those files by diffing two git trees through the API, so it still never checks out branch code. A hand-given `bump` can only raise the computed level.

## Problem

After #605 the person dispatching `toolkit-release.yml` picked patch, minor or major by hand, and the Release body was GitHub's generated commit list. Every behavior change already carries a change file with a Keep a Changelog `change_type`, so the level and the notes were being decided twice, once of them by memory.

The job may not run branch code: it holds `contents: write`. So the change files have to be read without a checkout and parsed by code that lives in the workflow itself.

## Decision

The step reads the `docs/changes/notes` tree at the base tag and at the master tip (`git/trees/<rev>:docs/changes/notes`), takes the tip paths absent from the base as added, and fetches each blob. An inline stdlib Python heredoc parses each first frontmatter block and stops, naming file and line, on any unreadable note before a tag is made. Level rules: any `breaking: true` → major; any added, changed, deprecated or removed → minor; only fixed or security → patch (removed is minor by the orchestrating session's 2026-12-13 ruling, as the ticket said). `bump` defaults to `auto`; a lower request is refused naming the computed level.

The body is `Level: <level>` plus titles under Added, Changed, Deprecated, Removed, Fixed, Security, written with `gh release create -F`. A run refuses when no change file was added, when there is no earlier v tag, or when the base tag has no Release (an orphan tag from a failed create would otherwise swallow its notes). The Release-only retry ignores `bump` and builds notes from the previous tag. `tests/scripts/test_toolkit_release_workflow.py` extracts the step's script and runs it against a stub `gh` serving a temp git repo.

## Alternatives rejected

- **Compare-commits API file list** — GitHub returns the file list once, capped at 300 files for the whole comparison, so a long gap between releases would silently drop notes.
- **Fetch a repo script from the tip and run it** — that runs branch code with a write token, which the job forbids.
- **changesets** — needs `package.json` and npm in a repo that has neither, and duplicates what change files already record.
- **Read modified notes too** — a note edited after an older release would raise the next level for a change that already shipped.

## Assumptions

- Valid while every note is a first `---` block of `key: <JSON>` lines (1887 of 1887 parsed at the branch base).
- Valid while only this workflow creates `v*` tags, as lightweight tags.
- Valid while a release adds fewer notes than the token's hourly API budget (one blob call each; ~1000/hr).
- Revisit if the tree endpoint's `<sha>:<path>` form fails on the first live dispatch; only the tag-name form was exercised live.

## Watch out for

- The frontmatter parser is a second copy beside `okf_core.parse_frontmatter` and `lib/change_note.py`; it cannot share code because the job runs no branch code.
- Group order here (Keep a Changelog) differs from `CHANGE_TYPES` order in agent-evals' built changelog.
- A `#123` in a title autolinks to a toolkit issue, though the numbers are agent-evals tickets.
- The stub mirrors only the API calls the workflow makes; a new call needs a stub route.
- A note renamed after the base tag counts as added.
