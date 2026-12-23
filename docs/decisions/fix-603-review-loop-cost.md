# #603: Cut the review loop's main-session cost

- **Status**: Accepted
- **Ticket**: agent-evals #603
- **PR**: [agent-toolkit#5](https://github.com/bcorey85/agent-toolkit/pull/5)
- **Date**: 2026-12-13
- **Reversibility**: two-way door. The changes are prompt text, one script argument form and one new fork skill, all reverted together.

## TL;DR

Standalone /review now runs the review loop on a Sonnet code-fork, and the main session only resolves inputs and relays the stop. Reviewers no longer supply a finding's level, which follows from the rule ID, and each checks its own labels before handing back. In a 5-tree smoke, main-session cost per run fell from about $0.67 to about $0.17, plus about $0.26 for the fork, with zero relabel round-trips.

## Problem

The bench (nativerev r1, arm C, 50 runs) found the Opus main session spent $36.24 of $117.29 on standalone /review. Native /code-review cost $19.73 in total. Three causes:

- **Label bookkeeping:** check-labels ran 402 times and its `--help` 283 times, with 115 relabel requests in 48 of 50 runs. Most failures were a level that disagreed with its rule ID.
- **Setup reads:** the main session read the source diff that every reviewer reads again.
- **Context growth:** the whole loop ran in Opus, so each turn re-read context that grew from about 20K to 64K tokens.

## Decision

- `scripts/lib/review_row_vocab.py` `check-labels` takes `--finding SEVERITY RULE_ID CLASS`, derives the level, and prints it back for the telemetry rows.
- The reviewer prompt tail in `skills/_shared/review-loop.md` lists the classes and the rule-ID source and has each reviewer self-check. Step 4 names the exact call.
- Step 1 picks reviewers from `--stat`/`--numstat` and file names only.
- The new `skills/review-run/SKILL.md` (`context: fork`, `agent: code-fork`) runs the loop. `/review` relays its stop through `code_relay.py`, the shape `/code` and `/review findings=` already use.

## Alternatives rejected

- **Keep the level and tell reviewers the mapping:** the level is a pure function of the rule ID, so asking for it only creates a way to be wrong.
- **Render the class list from the script into the prompt:** it avoids a duplicate list but adds a per-task call. The reviewer's own check catches drift, so the inline list was kept.
- **Keep /review in the main session and only trim reads:** label and setup fixes alone leave every loop turn in Opus. The earlier fork finding showed moving dispatch out cuts cache reads about 3x.

## Assumptions

- Valid while the review loop needs nothing only the main session has. Asks already end on a stop file with a `To go on:` line.
- Valid while key-catch rates at this branch stay within run-to-run noise. On nexus-new-2699 the branch missed 3 of 3 runs, and the r1 kit caught it in only 1 of 3 control runs.
- Revisit if a reviewer agent's Bash allowance is narrowed again so that it cannot run check-labels.

## Watch out for

- The nit cap is enforced by `_route_problems` in `lib/review_row_vocab.py`. Reviewers trim nits to pass their own check. Caps belong to #585.
- The class list in the prompt tail duplicates `FINDING_CLASSES`. A change to the tuple needs the prompt edited too.
- The installed `~/.claude` copy and the prompt must change together. An old script rejects the new three-value call.
- /close-branch still runs the loop in its own main session. This change covers standalone /review only.
