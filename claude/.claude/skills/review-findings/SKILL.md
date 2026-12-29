---
name: review-findings
description: The `/review findings=` run on a Sonnet code-fork. Called only by /review, /cc and /pr-comments, with args that start with `findings=`; never call it otherwise.
user-invocable: false
context: fork
agent: code-fork
model: sonnet
allowed-tools: [Agent, Bash, Read, Write]
---

# Review with findings

## Instructions

Read `~/.claude/skills/_shared/fork-runner.md` whole first and follow it. **End the run only at a STOP or at the end of the run.**

`<run folder>` is the fork-runner's run folder. `<repo>` is its absolute root. `<state>` is `<run folder>/seeded-loop.md`. The stop file is `<run folder>/review-stop.md`. The args start with `findings=`; the rest is the findings, or `resume` and the user's reply.

1. **Start the loop**, unless the text after `findings=` starts with `resume`. With no findings: end the run at once with one line asking for the findings, and start no loop. If `~/.claude/claude-comments.md` may hold inline comments, that line points the user at `/cc` rather than parsing that file here.

   With `base=<ref>`, run `python3 ~/.claude/scripts/lib/review_credit.py explicit-base '<repo>' '<ref>'` once. Stop on error before seeding or starting the loop. Use the JSON `base` and `scope` as `<base>` and `<scope>`.
   Otherwise use `standalone` scope: run `python3 ~/.claude/scripts/lib/review_credit.py review-base '<repo>'` once. Stop on error before seeding or starting the loop. Use the JSON `base` as `<base>`.

   `<stamp>` is this run's `date -u +%Y%m%dT%H%M%SZ`; the findings and loop-end files carry it, so a second run never overwrites them. Before you write `<state>`, follow `fork-runner.md` § Moving an earlier run's files aside with `seeded-loop.md review-stop.md`. Put its `moved` line about `seeded-loop.md` in the stop. Write a fresh `<state>` whose first lines hold `<stamp>`, `<base>`, `<scope>`, the lane, the PR number the findings came with, each seeded finding's `comment_id`, and whether the args say the user reported the findings; a resume reads them from there. Write the findings to `<run folder>/seeded-findings-<stamp>.json`:

   ```json
   {"findings": [{"file": "<repo-relative path>", "line": 1, "severity": "fix", "title": "<short title>", "detail": "<detail>", "level": "<must-fix|should-fix|nit>", "rule_id": "<core:M3|code:S1|...>", "class": "<bug|smell|...>", "user_reported": true, "stage": "<pr-human|cc>", "reflect_id": "<id, only when the args give one>"}]}
   ```

   Grade each new finding by the Severity section of `~/.claude/skills/_shared/reviewer/core.md` and the Pack rules of the matching file in `~/.claude/skills/_shared/reviewer/packs/`. Take them from the args: a findings file, `/cc` entries (`path`, `line`, `body`, `id` — highest priority, user-authored), PR comments, a `/review` report, a `/reflect` report, or findings the caller pasted. For a bare `/reflect` id, take the file, line and text from `python3 ~/.claude/scripts/telemetry/reflect_rows.py list --repo '<repo>'` and keep the id as `reflect_id`; end the run with one line naming an id it does not print. Every finding needs `user_reported`: `true` for a defect that the user or a PR comment, a bot's too, reports, `false` otherwise (including a new requirement or change of direction). A `/reflect` finding is `false`; one that came as a `/cc` comment stays `true`. Set `stage` `pr-human` on a finding a person found reading the PR; seed stamps PR comments itself and gives `cc` to a finding with no stage.

   - When `/pr-comments` already seeded the supplied JSON in `<repo>`, copy it unchanged to `<run folder>/seeded-findings-<stamp>.json`. Keep its original credit and line stamps; do not reseed it.
   - For new findings, run `python3 ~/.claude/scripts/review/fix_loop_end.py seed --repo "<repo>" --findings "<run folder>/seeded-findings-<stamp>.json"`, with `--pr-comments <file>` when the args carry the fetch output. On exit 2, fix the input and rerun. If the seed reports `failed`, carry the stamped file through the loop and report the failure in step 2.

   When a finding names no file, resolve its target file before you write the findings file or start the loop: search the repo for the symptom and symbols in the finding, read the candidate it names, and put that repo-relative path in the finding. If the search finds no candidate, end with one line naming the finding and saying no file matched; never guess a path to fill the findings JSON.

   Then run the review loop in `~/.claude/skills/_shared/review-loop.md` with these inputs:
   - `<repo>`; `<state>`; the seeded findings are `<run folder>/seeded-findings-<stamp>.json`.
   - `<base>` and `<scope>` as resolved above; include uncommitted work in the diff.
   - Lane: the args' `lane: <name>`, else `eng-spec` when `plan=` names an eng-spec `spec.md`, else `code`.
   - `plan=<path>`: the plan.
   - `no-review`: `<round budget>` 1; else 2.
   - `+fast`: model `haiku`.

2. **Handle the loop's result block** when it ends. In either stop below, include `coverage` verbatim when present, unless the stop is cut, on its own line outside credit, and the combined `HELPER TRIAL:` line if present, outside the findings.
   - `action: ask`: write each ask (id, `file:line`, title, detail) plus blockers, failed checks and nonempty `strays`, `unread` and `read_in_part` to the stop file and STOP. Never rule a user-handed ask yourself.
   - `action: done`: write `<run folder>/loop-end-<stamp>.json` from the result block and `<state>`, then run each of these that applies; a failure never blocks:

     ```json
     {"repo": "<repo>", "reason": "<reason>", "blocker": "<blocker text>" | null, "findings": [{"file": "<path>", "line": 1, "title": "<title>", "status": "<fixed|skipped|rejected|open|advisory>", "reason": "<skip or reject reason>", "ruled_by": "<user|session, on rejected only>"}]}
     ```

     `ruled_by` is `user` when the user's own reply rejected the finding, else `session`. Run `escape` after every finished loop, one with no user-reported finding too.

     ```bash
     python3 ~/.claude/scripts/review/fix_loop_end.py escape --state <run folder>/loop-end-<stamp>.json [--lane <lane>]
     python3 ~/.claude/scripts/review/fix_loop_end.py reply --state <run folder>/loop-end-<stamp>.json --aikido "<path>:<line>=<comment_id>" [--aikido ...] [--pr <number>]
     ```

     Then write their `notes`, `replies` and `failures`, the `reply` command's `command` copied unchanged into a `bash` fence (text for the main session to show: the user runs it to post the replies), `reason`, each `fixed`, `skipped`, `advisory` and `rejected` finding in one line, each `open` finding, any `blocker` and `failed_check`, each `strays`, `unread` and `read_in_part` line that is not `none`, and `credit` to the stop file.

   - `escape` records the outcome of each seeded `/reflect` violation and logs the seeded findings with `user_reported: true`. Pass `--lane <lane>` when the args name one. Live escape rows are deduped across runs; a pre-credit finding already logged at PR triage keeps its identity when fixed. On exit 4, continue and name the failure in the stop file.
   - `--aikido`, one per seeded finding that is an Aikido PR comment (`author` is `aikido-pr-checks[bot]`, or the body carries `@AikidoSec` / `app.aikido.dev`, and it has a `comment_id`). With them, `--pr` with the PR number the findings came with. The command posts nothing: only the user posts a reply on a PR.

   Offer one unlogged guard per logged escape class group in your closing line, per `~/.claude/skills/_shared/escape-ratchet.md`.

3. **End the run** per `fork-runner.md` § Ending the run hands back. A STOP that waits on the user (an `ask`, a `blocker`, an unresolved `failed_check`, or `open` findings) ends with `To go on: /review findings= resume --repo <repo> <your feedback>`; a finished run with `credit: recorded` has no `To go on:` line.

4. **Resume** (the text after `findings=` starts with `resume`; the rest is the user's reply to the stop file). Read the stop file and `<state>`; `<stamp>`, `<base>`, `<scope>`, the saved addendum HEAD if present, the lane, the PR number, the `comment_id`s and the user-reported flag are the ones `<state>` holds.
   - The loop stopped on `action: ask`: go to the review loop's Step 6 with the rulings, then step 2. Leave the saved state untouched until Step 6 checks the tree.
   - The loop ended `action: done` and the reply gives new fix findings: start a new run at step 1 with a new `<stamp>`.
   - The reply reports a defect only for logging: copy the last loop-end JSON to a new `<stamp>` and set its `findings` to `[]`; no fix ran for this defect. Write only the new defect to its paired findings JSON and seed it in `<repo>`. Run step 2's `escape` with the new loop-end JSON, then end with the last stop.
   - The reply reports no defect or finding: start no loop and log nothing.

## Arguments

$ARGUMENTS
