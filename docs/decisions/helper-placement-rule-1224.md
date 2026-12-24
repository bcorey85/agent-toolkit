# agent-evals #1052: Shared prompt rules have one home file

- **Status**: Accepted
- **Ticket**: agent-evals #1052
- **PR**: `(pending)`
- **Date**: 2026-12-24
- **Reversibility**: two-way door — revert the prompts and the build script; no data or API change

## TL;DR

A rule that several prompts share is written once, in `skills/_shared/rules/<name>.md`, and `build_prompts.py` fills it into every prompt that marks it. The definition of a copy and the helper placement rule are the first two. Sharing the placement rule meant choosing one size limit, so the coder now extracts generic steps of more than two lines.

## Problem

The coder and the smell reviewer each stated where a generic helper goes, in their own words. The two disagreed on size: the coder extracted "more than a few lines" and the reviewer flagged more than two, so the coder could leave a step that the reviewer then sent back.

The earlier build could share one passage only. Its marker, source pack and target agent were constants in the script, so each new shared rule needed a code change, and more shared rules are coming.

## Decision

Each shared rule has one home file. A prompt marks the spot with `<!-- name -->...<!-- /name -->`, and `claude/.claude/scripts/tools/build_prompts.py` (renamed from `build_reviewers.py`) fills every pair under `agents/`, `skills/` and `rules/`, then builds the reviewer agents. A new rule or reader needs a file or a marker pair, and no code.

The home holds only what every reader acts on; orders to one reader stay in that reader's prompt. The placement rule uses the reviewer's limit, more than two lines, which the user chose. In the rule meter both the new and the old text passed 3 of 3 runs for each agent. That shows no loss and is under the 8-run floor.

## Alternatives rejected

- **A second constant pair, or a table of names in the script** — every new rule would need a code change.
- **Resolve markers only in the built output** — skills that read a pack at run time, and hand-written agents, would see an empty marker.
- **Home files in `claude/.claude/rules/`** — files there load as rules on their own.
- **"More than a few lines" for both prompts** — the reviewer would stop flagging small generic steps.
- **The coder's whole paragraph as the shared text** — the reviewer would read orders about exports, tests and hand-backs.
- **Parameters or per-reader variants** — a reader that needs different words has a different rule.

## Assumptions

- Valid while every reader can act on the same words. Revisit if a reader needs a variant.
- Valid while no scanned prompt needs a one-word lowercase HTML comment for another purpose, because the build reads it as a marker.
- Revisit the size limit if coder diffs start to fill with small extracted helpers.

## Watch out for

- **Lost marker pair**: `--check` passes when one prompt loses its pair while another keeps it. Only the diff shows it.
- **Hand edits**: a build overwrites an edit inside a filled passage. `--check` names the home file to edit.
- **Coder extracts more**: the new limit partly undoes the 2026-12-19 edit that raised it to cut bloat.
- **Other statements of the rule**: `skills/architect-core/SKILL.md` still states part of it by hand (agent-evals #1065), and so does the global `CLAUDE.md`, which the build does not scan.
- **Prompt wording**: an edit to a home file changes every reader at once, so it needs a rule meter run for each of them.
