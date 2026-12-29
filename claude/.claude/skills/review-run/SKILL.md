---
name: review-run
description: The /review review loop run on a Sonnet code-fork. Called only by /review with the loop inputs it resolved; never call it otherwise.
user-invocable: false
context: fork
agent: code-fork
model: sonnet
allowed-tools: [Agent, Bash, Read, Write]
---

# Review run

## Instructions

Read `~/.claude/skills/_shared/fork-runner.md` whole first and follow it.

`<state>` is `<run folder>/review-run-loop.md`. The stop file is `<run folder>/review-stop.md`.

1. **Start**, unless the args start with `resume`. The args hold one `key=value` per line:
   - Required: `repo`, `base`, `scope`.
   - Optional: `plan`, `phase`, `notes` (a notes file), `model`, `lane` (loop lane).
   - Trailing `HELPER TRIAL:` lines (caller observations, never notes).

   Before you write `<state>`, follow `fork-runner.md` § Moving an earlier run's files aside with the file names of `<state>` and the stop file. Put each `moved` line it prints about a state file in the stop.

   Write all supplied inputs at the top of a fresh `<state>` for resume. Run the review loop in `~/.claude/skills/_shared/review-loop.md` with those inputs and `<state>`.

2. **End the run** per `fork-runner.md` § Ending the run hands back when the loop ends. Add `round` on `action: done`. On `action: ask`, end with `To go on: /review resume --repo <repo> <your ruling>`; a finished run with nothing waiting on the user has no such line.

3. **Resume** (the args start with `resume`, then `repo=<repo>`):
   - The rest of the args is the user's ruling. When `<state>` does not exist, use `<run folder>/review-loop.md`, unless `review-run-loop.prev.md` exists: then end with one line saying that a /code phase started since and moved the state there, so run /review again.
   - Read `<state>` and restore all saved inputs (`repo`, `base`, `scope`, `plan`, `phase`, `notes`, `model`, `lane`) and the saved addendum HEAD if present. Read the stop file. Go to `~/.claude/skills/_shared/review-loop.md` Step 6 with the rulings, then step 2.

## Arguments

$ARGUMENTS
