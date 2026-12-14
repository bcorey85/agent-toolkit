---
name: review-run
description: The /review loop run on a Sonnet code-fork. Called only by /review with the loop inputs it resolved; never call it otherwise.
user-invocable: false
context: fork
agent: code-fork
model: sonnet
allowed-tools: [Agent, Bash, Read, Write]
---

# Review run

## Instructions

Read `~/.claude/skills/_shared/fork-runner.md` whole first and follow it. **End the run only at a STOP or at the end of the run.**

`<run folder>` is the fork-runner's run folder. The stop file is `<run folder>/review-stop.md`. `<state>` is `<run folder>/review-loop.md`.

1. **Start**, unless the args start with `resume`. The args hold one `key=value` per line, as /review wrote them: `repo`, `base`, `scope`, and, when present, `plan`, `phase`, `notes` (a notes file), `model` (pass it as `model` to every reviewer and coder), then any `HELPER TRIAL:` lines (caller observations, never notes). Write those inputs at the top of a fresh `<state>` for resume. Run the review loop in `~/.claude/skills/_shared/review-loop.md` with those inputs and `<state>`. Make no edit in the repo until it ends.

2. **Write the stop** from the loop's result block when it ends:
   - `action: done`: `reason`, each `fixed`, `skipped`, `advisory` and `rejected` finding in one line, each `open` finding, any `blocker` and `failed_check`, and `credit`. When `credit` is not `recorded`, say that the push check will remind about this tree when it changes code (it never blocks the push) and why, and that merge needs the credit.
   - Either action: each `strays` line that is not `none`, and the combined `HELPER TRIAL:` line if present.
   - `action: ask`: each ask (id, file:line, title, detail), blocker and failing check. Never rule a user-handed ask yourself. End with `To go on: /review resume <your ruling>`.

   A finished run with nothing waiting on the user has no `To go on:` line. Per `fork-runner.md`, make the stop file your final reply.

3. **Resume** (the args start with `resume`; the rest is the user's ruling): read the stop file and `<state>`, go to the review loop's Step 6 with the rulings, then step 2. Leave the saved state untouched until Step 6 checks the tree.

## Arguments

$ARGUMENTS
