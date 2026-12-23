---
name: review-run
description: The /review and /close-branch review loop run on a Sonnet code-fork. Called only by /review or /close-branch with the loop inputs they resolved; never call it otherwise.
user-invocable: false
context: fork
agent: code-fork
model: sonnet
allowed-tools: [Agent, Bash, Read, Write]
---

# Review run

## Instructions

Read `~/.claude/skills/_shared/fork-runner.md` whole first and follow it. **End the run only at a STOP or at the end of the run.**

`<run folder>` is the fork-runner's run folder. `<state>` is `state` from the args when set (inside `<run folder>`), else `<run folder>/review-run-loop.md`. The stop file is `<run folder>/close-review-stop.md` when `close_check=true` or `<state>` is `<run folder>/close-review-loop.md`, else `<run folder>/review-stop.md`.

1. **Start**, unless the args start with `resume`. The args hold one `key=value` per line:
   - Required: `repo`, `base`, `scope`.
   - Optional: `plan`, `phase`, `notes` (a notes file), `model` (pass it as `model` to every reviewer and coder), `close_check` (`true` enables close check), `ci_gate` (ruled CI run), `criteria` (ticket, task dir or plan), `lane` (loop lane, e.g. `verify`), `state` (state file path inside `<run folder>`).
   - Trailing `HELPER TRIAL:` lines (caller observations, never notes).

   Before you write `<state>`, run `python3 ~/.claude/scripts/code/write_stop.py --start <state file name> <stop file name>` in your starting directory. Never run it on a resume. Put each `moved` line it prints about a state file in the stop.

   Write all supplied inputs at the top of a fresh `<state>` for resume. Run the review loop in `~/.claude/skills/_shared/review-loop.md` with those inputs and `<state>`. Make no edit in the repo until it ends.

2. **Write the stop** from the loop's result block when it ends:
   - `action: done`: `reason`, `round`, each `fixed`, `skipped`, `advisory` and `rejected` finding in one line, each `open` finding, any `blocker` and `failed_check`, `credit`, and when `close_check=true`, the `reviewed_tree`, exact `credit_command` and `criteria` (result, gaps, deferred, checklist), when present.
   - Either action: `coverage` verbatim when present, on its own line outside credit; each `strays` line that is not `none`; and the combined `HELPER TRIAL:` line if present.
   - `action: ask`: each ask (id, file:line, title, detail), blocker and failing check. Never rule a user-handed ask yourself. End with `To go on: /close-branch resume <your ruling>` when `close_check=true`, else `To go on: /review resume <your ruling>`.

   A finished run with nothing waiting on the user has no `To go on:` line. End the run per `fork-runner.md` § Ending the run hands back.

3. **Resume** (the args start with `resume`):
   - When the text after `resume` starts with `state=<path>`, use that `<state>`, use `<run folder>/close-review-stop.md` as the stop file when `<path>` is `<run folder>/close-review-loop.md` (else `<run folder>/review-stop.md`), and pass the rest as the user's ruling.
   - Otherwise use `<run folder>/review-run-loop.md` as `<state>` (`<run folder>/review-loop.md` when neither it nor `review-run-loop.prev.md` exists; with only the `.prev.md`, end with one line: a /code phase started since and moved the state there, so run /review again) and `<run folder>/review-stop.md` as the stop file, and pass all text after `resume` as the user's ruling.
   - Read the stop file and `<state>`, restore all saved inputs (`repo`, `base`, `scope`, `plan`, `phase`, `notes`, `model`, `close_check`, `ci_gate`, `criteria`, `lane`) and the saved addendum HEAD if present from `<state>`, go to `~/.claude/skills/_shared/review-loop.md` Step 6 with the rulings, then step 2. Leave the saved state untouched until Step 6 checks the tree.

## Arguments

$ARGUMENTS
