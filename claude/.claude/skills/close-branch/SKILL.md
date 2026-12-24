---
name: close-branch
description: Close a finished branch once with branch review, criteria, and cleanup. Use for "close the branch", "/close-branch", and the plan's Close pass. Route later committed corrections to addendum review.
allowed-tools: [Bash, Read, Write, Edit, Glob, Grep, LSP, Agent, SendMessage, AskUserQuestion, Skill]
---

# Close branch

One close of the finished branch, run by the main session: every reader looks at one frozen tree at the same time, you decide on everything they found, you fix it in one batch, fresh reviewers read the fixes, then one reader checks the criteria, and the checks run once, last, on the final code. Reviewers never edit.

## Step 1: scripts first

Run `python3 ~/.claude/scripts/lib/close_state.py status .` in the branch checkout before resolving a plan or dispatching reviewers. On `stop`, report the reason and stop; never fall back to a full review. Route by `action`:

- `done`: report the branch already done at `commit` and stop.
- `addendum`: run `/review base=<base>` on the committed delta. Report it as an addendum, without a close check or credit requirement. Stop after its result; the original done commit stays the base.
- `close`: continue below.

`<repo>` is the branch checkout's absolute root. `<run folder>` is `git -C '<repo>' rev-parse --path-format=absolute --git-path code-phase` (create with `mkdir -p` before writing).

When `$ARGUMENTS` starts with `resume`, read `<run folder>/close-review-loop.md` and restore its inputs in place of Steps 1 and 2. Take Step 2's snapshot: unless it equals the saved `ask_tree`, stop, name the paths of `git diff --name-only <ask_tree> <new tree>`, and ask for a fresh close. Then apply only the rulings the user gave (typed, or listed by `python3 ~/.claude/scripts/code/phase_rulings.py list <repo> --by user`), record them in `<state>` and, with a plan, in `03-decisions.md` or `## Plan Deviations`. Leave each unanswered ask held, and go on at Step 3.

Run `python3 ~/.claude/scripts/lib/close_state.py resolve-task .`, with `--task-dir <exact folder>` when supplied and `--plan <plan file>` when supplied. If the caller names a plan, pass its folder as `--task-dir`.

- If the resolver found no match and the caller confirms no associated task, retry with `--no-task` instead of choosing an unrelated folder. Do not combine it with a plan or task path.
- On any other `stop`, resolve the exact folder before proceeding; a legacy plan needs a deletable folder under `docs/plans`.

Only a null `task_dir` means there is no folder to clean up. Keep the returned plan, exact folder and original criteria target through cleanup.

`extra_files` lists the files in the task folder that are not plan files. Before Step 2, move each one worth keeping out of the folder with `git mv`, unchanged, and commit. Step 6 names the rest.

When the task dir has a `00-ticket.md`, first refetch the ticket per `~/.claude/skills/_shared/jira-ticket.md` and rewrite that file's `## Comments` section from it. When git tracks the file, commit the refreshed copy right away, before the review. When the task dir holds `prior-work.md`, run `/escape prod`.

Run from the repo root. If the caller supplied `base=<ref>`, append `--base <ref>` to this command:

```bash
python3 ~/.claude/skills/refactor/scripts/refactor_flow.py branch-prep
```

Note the base it prints as `<base>`, and keep the reviewer prompt and row it prints. Ignore its `NEXT:` line: this file has the steps. Unless already read this task or blinded, also run `python3 ~/.claude/scripts/tools/toolkit_brief.py`. Keep the weekly notes to yourself; continue on empty output or error. Then run, in one response:

```bash
python3 ~/.claude/scripts/code/concentration.py <base>
python3 ~/.claude/scripts/code/phase_change_file.py --branch <base>
```

plus two branch hygiene checks on `<base>...HEAD`: (a) grep branch-touched doc files for stale merge-blocking placeholders (`pending.*(gate|phase|run)|TBD|TODO|FIXME`), and (b) list any newly added ticket-named one-off scripts under `scripts/` or `bin/` (`*<ticket-id>*`).

`concentration.py` counts commits only, so commit the last feature phase first. Keep both concentration counts and the `Diff split:` line for the recap; when it prints `TRIGGERED` or a `Collapse pass:` line, the recap's `Next:` line starts with that `/refactor simplify` run. Each `OVERSIZED:` and `TEST-FANOUT:` line, and each hygiene hit, is a finding for Step 3.

If the branch change-note check exits nonzero, stop and report its output before dispatching reviewers.

The ticket's ACs are always in scope, plan or no plan. `<criteria>` is the ticket, task dir or plan resolved here or named by the caller.

For a ticket-only run with no task dir: GitHub issues pass directly as `<criteria>` (each as its url or `owner/name#n`, space-separated) with no `00-ticket.md` written into the repo; any other ticket is fetched per `~/.claude/skills/_shared/jira-ticket.md` into `00-ticket.md` in the folder `bash ~/.claude/scripts/tools/resolve-task-dir.sh --branch-home` prints, and that folder is the task dir and `<criteria>`.

When the repo's CLAUDE.md or the lane brief says `merge_gate.py` lands this branch, run `python3 ~/.claude/scripts/tools/lane_check.py .` here, and again before Step 6 if the branch changed since. A `settled` failure is an ask: never write its `asked` line without a ruling. Any other `FAIL` except `excluded` is a blocking finding for Step 3. One still failing before Step 6 is an open item that stops cleanup. List the `excluded` files in the recap for the orchestrating session to read.

## Step 2: first review, all at once on a frozen tree

1. Run `python3 ~/.claude/scripts/lib/close_state.py preflight . --base <base>`. Stop before dispatch on refusal.
2. Run `python3 ~/.claude/scripts/code/write_stop.py --start close-review-loop.md --repo '<repo>'` and name each file it moved in the recap. `<state>` is `<run folder>/close-review-loop.md`. Write it after every step: `<base>`, plan, task folder, criteria, the reviewers sent, each finding with its status (`fix`, `ask`, `advisory`, `fixed`, `skipped: <reason>`, `rejected: <reason>`), each ruling with who and when, each check result, and each stray.
3. Take the **snapshot**: `python3 ~/.claude/scripts/lib/worktree_snapshot.py` from `<repo>` prints the tree id of all work, untracked files included. Keep it as `<first tree>`. Save it in `<state>` as `reviewed_through` once every report below is in. Edit nothing until then.
4. Send these in ONE message, with no `model`:
   - `code-reviewer`: the prompt of `~/.claude/skills/_shared/review-loop.md` § Step 3 for `branch-exit`, both lenses as two angles, over every changed file, with `Ticket criteria:` and the ticket's criteria and comment rulings verbatim, the run notes, and the repo's test and scope limits. Add this block:

     ```
     This is also the security review. For each rule the branch adds or changes about who may see or do something, or
     what a record may hold, list every route to that record: screens, API reads and writes, data in and out, documents and
     messages, admin and history, background jobs, unchanged files included. Say for each route whether the rule
     holds there, with file:line. A route that skips the rule is a finding.
     Also name each changed path whose failure would do real harm and that no test covers, AC or not.
     After your own list, read <run folder>/quality-read.md when it exists: the builder's claims to test, not proof.
     End with `Not read:` and each changed or high-risk file you did not read in full, or `Not read: none`.
     ```

   - `smell-reviewer`: the prompt `branch-prep` printed, verbatim, then: `Also judge the branch against each line of ~/.claude/skills/coder-core/quality-read.md.`
   - `docs-reviewer`, only when the branch changes an API, a config, a command or a doc: the same review-loop prompt.
   - `domain-language-reviewer`, only when the repo tracks a glossary: the same review-loop prompt.
5. While they run, read the diff yourself for a behavior change, a dropped case or a cross-file break. Run nothing that rewrites files.
6. Wait for every report. Then take the snapshot again. When it is not `<first tree>`, name the changed files from `git diff --name-only <first tree> <new tree>` and stop.

## Step 3: triage, then one batch of fixes

**Collect.** Check each reviewer report as § Step 4 of the review loop says (read in part, labels, merging). Then make one list of every finding, criteria gap, weak or weakened test, concentration and hygiene hit, and your own findings. A problem that a report mentions only in prose is a finding too. Grade ungraded ones by the Severity section of `~/.claude/skills/_shared/reviewer/core.md` and its packs. An `OVERSIZED:` or `TEST-FANOUT:` line that no rule grades higher is a nit.

**Decide before any edit.** Give every finding one end first, then edit:

- **The user decides** (`ask`): a change to a ticket AC, a product or scope choice, `CLAUDE.md`, `CLAUDE.local.md`, `AGENTS.md` or `settings.json`, a dependency, whatever **Tradeoff decisions** in `~/.claude/skills/code/SKILL.md` holds, and any fix that gives or takes access to see, change or delete something where no AC asks for it.
- **You decide** the rest: `fix`, or `rejected` only when the claim is wrong or the choice is contained and you can defend it. Never reject a must-fix for its cost. A should-fix left in needs its reason in the recap.
- **Deferred:** nits, and tests that miss the core's impact bar. List them in the recap; file no ticket unasked.

When the user must decide something, hold that finding and every fix that depends on the answer. Fix the rest and take it through Step 4, so the user is asked once, with the other work done. Then stop before Step 5: save the snapshot as `ask_tree` in `<state>`, put every ask in one list with its context, what waits on it and your recommendation, and end with `To go on: /close-branch resume <your ruling>`. When nothing can be fixed without the answers, stop at once. A lane puts the list to its orchestrating session.

**Fix the batch.** You make the edits, by `~/.claude/skills/coder-core/SKILL.md` § Fixing a review finding and § Tests are yours. With a plan, first run `python3 ~/.claude/scripts/lib/domain_language.py '<plan>'` and follow the word rulings it prints. Take the snapshot before and after: they are `<pre-pass tree>` and `<after-pass tree>`. Touch only what a finding asks for, at every site with the same defect, and update every caller. A new question goes back to **Decide before any edit**.

**Check the batch** with the review loop's § Step 5 list, items 1 to 3: format, strays, guards. Read your own diff once against `~/.claude/skills/coder-core/quality-read.md` and fix what it shows. Run no test, lint or type check here: they run once, in Step 5. A removed lock or transaction, or a gutted change, stops the close.

## Step 4: independent review of the fixes

Skip this only when the snapshot equals `reviewed_through` in `<state>` and every file a report listed under `Not read:` has been read since; a resume checks this too. With no fix, send one `code-reviewer` for the files not read.

Save `git diff <reviewed_through> <after-pass tree>` to `<run folder>/fix.diff`: every change no reviewer has read. Send fresh agents in one message, never one that has already reported, with the review loop's § Step 3 prompt, `prior findings:` with each status, and the path of `fix.diff`:

- `code-reviewer`: the fix diff, every caller of what it changed, each file under `Not read:`, and, with the Step 2 block, every route of each access, deletion, money or stored-data rule the fixes touch. When the fixes touch more than eight files, the whole branch once; after that, only what is new. Cost and time never narrow this read: when a limit is close, stop and tell the user what is unread.
- `smell-reviewer`: the fix diff, with the `quality-read.md` line.

When every report is in, set `reviewed_through` to the tree they read. Take what they find through Step 3, then review that fix the same way. Go on only when a review leaves nothing to fix: a number of rounds never earns credit. When the third review of this close still asks for a fix, or a fixed finding comes back, stop and show the user what is left.

Before Step 5, go through every report of this close once more, prose included, and every ask. A problem that nobody fixed or ruled goes back to Step 3.

## Step 5: criteria, then the checks

1. **Criteria.** With criteria, send `plan-verifier` on the code as it now stands, with no `model`:

   ```
   repo: <repo>
   head: <HEAD sha>
   ticket: <criteria label, or none (plan-only)>
   criteria owner: <session or plan, when Step 1's sources name one; else omit>
   plan: <plan or none>
   decision log: <task dir>/03-decisions.md (when present; read for sign-offs)
   diff scope: base <base>; `git diff <base>` covers committed and uncommitted changes
   criteria file: <acceptance-criteria.md, when present>
   ```

   Never check the criteria yourself in place of plan-verifier. When its answer skips a criterion you sent, ask once more. Fix what it shows as not met by Step 3; those fixes get a review only when a round is left.
2. **Checks, once, last.** Run the tests, lint and type checks of the parts `git diff --name-only <base>` shows, with the commands the repo documents (CLAUDE.md, README, package scripts, CI workflow), and each plan Automated Verification command those do not already cover. Never run a whole suite: the repo's CI runs it. A command answered from a cache counts as run; never clear or move a cache. Write the output to `<run folder>/close-check.log`. Fix a failure the branch caused and rerun only the command that failed. Call a failure older than the branch only after the same test fails on a copy of the base. Report each command with its result, and when the repo has no CI, that the whole suite was not run.
3. **Credit.** Take the snapshot as `reviewed_tree`. Then write the credit row. A later defect counts as a review escape only when this row exists, so a close with open findings or a failed check writes it too:
   `python3 ~/.claude/scripts/review/loop_credit.py record '<repo>' --base <base> --scope branch-exit --reviewers <each reviewer sent, without plan-verifier>`.
4. **Rows.** Write the review loop's § Rows with `lane=verify scope=branch-exit`, `iter=1` for Step 2 and one more for each later review. Each gap plan-verifier found gets a finding row with `gate=plan-verifier`. The first `smell-reviewer` run uses the row `branch-prep` printed, per `~/.claude/skills/_shared/refactor-rows.md`. Log each deferred finding with `scope=branch-exit gate=branch-exit actioned=deferred`.

## Step 6: recap

Write the branch row, from the repo root, with `<base>` from Step 1 and `--task-dir <plan folder relative to the repo root>` whenever Step 1 resolved a folder, including ticket-only runs:

```bash
python3 ~/.claude/scripts/telemetry/log_branch_row.py --repo <repo> --base <base> [--task-dir <plan folder>]
```

On exit 4 a source or write failed. Put stderr under Open items and continue. Claim the recap row was written only when the output confirms the append.

Run, in one response, from the repo root:

```bash
node ~/.claude/skills/stage/scripts/stage.mjs --run
git diff --stat <base>
```

Run `rg -n -i 'sign-?off' <files>` on the decision log and plan file when they exist.

Run the deferred queue read:

```bash
~/.claude/scripts/tools/deferred_findings.py
```

Companion branches: report each companion branch the spec names with its PR URL or `none`. Do not turn publication status into a next step.

Write the recap below to `<run folder>/close-recap.md` with the Write tool, after the last write of `<state>`, then print it. Assemble it from what you already hold; never dispatch an agent for it and never re-read code for it:

```
## Branch recap — <repo> @ <branch>

<Lead with the result in ordinary use or the practical limit that matters most. Trace the main behavior path and link the code or doc to read first.>

<From the existing surprise read and review evidence, surface any material mismatch with a reasonable expectation, even if intentional. Give the trigger, who is affected, the consequence, any workaround and file:line evidence. Distinguish verified outcomes from open questions and intended trade-offs from defects. Omit if none.>

<Report material changes to test expectations and why, separately from review or verification gaps. Omit if none.>

### Change map                    (from git diff --stat)
### Close pass                    (findings by reviewer: fixed / shown wrong / deferred / ask; each should-fix ruled to stay in, with its reason; the reviews; each check command with its result; the criteria result, with each `no-test` AC and its reason, or `no-test: none`; credit recorded/not recorded; deferred close-pass rows)
### Helper search                 (the reports' HELPER TRIAL: lines in one line, if any; not findings)
### Criteria changes              (each sign-off line rg printed: the AC, what changed, who signed, when)
### Not checked here              (each `unchecked` item and who checks it: CI or a person; or "none")
### Files cleanup deletes         (the plan folder, and by name each file still in `extra_files`; or "none")
### Concentration                 (paste concentration.py's Concentration gate: and Diff split: lines verbatim, including any TRIGGERED or OVERSIZED: verdict)
### Deferred findings             (deferred_findings.py's line as printed, or each row triaged fixed / stale / carried)
### Companion branches            (<repo>@<branch> — <PR url, or "no PR", or "not pushed">; or "none")
### Smoke-test checklist          (concrete verification steps from the verifier's checklist and every human-only item — no empty section or <model> placeholders)
### Open items                    (asks and blockers only)
### Still unstaged                (from stage.mjs, blast-radius order)

Next: <the local completion action from Step 7>
```

Build Criteria changes from the `rg` output only. A sign-off that another session wrote, not the user, is listed as `not the user's sign-off: the AC stands`. Write `none` only when `rg` printed no line. Any report that says whether an AC was cut or narrowed, the hand-back included, repeats this section.

A user close writes no evidence and ticks nothing in the plan. Only an autonomous lane ticks its Close pass, once, in Step 7.

## Step 7: commit and guarded cleanup

- **User close:** Obtain the existing approval after the recap, before any local commit or deletion. Read CI status for the reviewed commit with `gh run list --branch <branch> --json headSha,status,conclusion`. Report it as information, without asking the user to wait, push, or open a PR. Do not delay local completion for CI alone.
- **Autonomous lane:** Before publishing, confirm the commit's `git rev-parse <commit>^{tree}` equals `reviewed_tree`. Publish that commit if CI needs it under existing authority; do not integrate remote changes. Wait for green CI covering that commit, which runs the whole suite. Stop without cleanup if CI fails. Before writing closing evidence and ticking, take the snapshot again and stop unless it still matches `reviewed_tree`.

For an autonomous tick, first read and keep the ADR decision with `python3 ~/.claude/scripts/lib/close_state.py check-plan . --plan <plan>`. Stop on refusal. Then, with credit recorded and before `prepare-cleanup`, tick each open Success Criteria box of the Close pass whose check passed, with one evidence line under it, and run `python3 ~/.claude/scripts/code/plan_edit.py tick <plan> <N>` once. Go on only after it succeeds. Write only evidence and tick marks in the selected plan before deletion.

From the same branch checkout, before drafting or deleting, run `python3 ~/.claude/scripts/lib/close_state.py prepare-cleanup . --reviewed-tree <reviewed_tree>` with `--plan <absolute plan file>` and `--task-dir <absolute task folder>` when resolved in Step 1. If Step 1 used `--no-task` and no task was added, pass it again. After an autonomous tick, add `--after-tick --reviewed-adr <pre-tick yes|no>`. The guard permits differences only in the selected plan file and refuses a changed ADR decision. Use only the returned `task_dir`; stop on refusal. Commit any reviewed changes and approved cleanup, without adding unrelated changes.

If `prepare-cleanup` returns an `extra_files` name the recap did not list, stop: add it to the recap and print it again, and for a user close get the approval again. An autonomous lane does this too. Pass `--extra-file <name>` for each listed file to the command below.

After an autonomous tick in a plan git tracks, commit the ticked plan before the command below.

- `adr: yes`: run `/adr close <task_dir>` (omit the path only when `task_dir` is null). Give it the selected plan, reviewed branch base, ticket source and the listed extra files. Commit the checked ADR and any guarded deletion.
- `adr: no`: with a returned folder run `python3 ~/.claude/skills/adr/scripts/adr_flow.py cleanup-close --task-dir <task_dir> [--extra-file <name>]...`, then commit the deletion if tracked. Without a folder, skip deletion.

Do not delete by hand after a refusal. Run `python3 ~/.claude/scripts/lib/close_state.py done .` with `--adr <committed ADR path>` for `adr: yes`. Report done only from its `action: done` and committed boundary.

## What NOT to do

- Never edit while a reviewer reads, and never give a reviewer your own view of what it should find.
- Never let an earlier check stand for a later tree.
- Never commit or delete the plan folder before the user approves after reading the recap (except an autonomous lane with go-ahead).
- Never trust `Phase Status` checkboxes.

## Arguments

$ARGUMENTS
