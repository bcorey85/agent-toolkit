---
name: close-branch
description: Close a finished branch once with branch review, criteria, and cleanup. Use for "close the branch", "/close-branch", and the plan's Close pass. Route later committed corrections to addendum review.
allowed-tools: [Bash, Read, Write, Glob, Grep, Agent, AskUserQuestion, Skill]
---

# Close branch

One pass over the finished branch: the structure reviewer reads the tree, one coder fixes its blocking findings, and the review loop reviews the whole branch, has plan-verifier check the criteria, then runs the full check once. Reviewers never edit.

## Step 1: scripts first

Run `python3 ~/.claude/scripts/lib/close_state.py status .` in the branch checkout before resolving a plan or dispatching reviewers. On `stop`, report the reason and stop; never fall back to a full review. Route by `action`:

- `done`: report the branch already done at `commit` and stop.
- `addendum`: run `/review base=<base>` on the committed delta. Report it as an addendum, without a close check or credit requirement. Stop after its result; the original done commit stays the base.
- `close`: continue below.

`<run folder>` is `git rev-parse --path-format=absolute --git-path code-phase` (create with `mkdir -p` before writing).

When `$ARGUMENTS` starts with `resume`: if Step 4 stopped on `action: ask` (`<run folder>/close-review-loop.md` holds pending asks), skip Steps 1–3 and resume Step 4 directly with the rulings; if Step 3 held on a decision, skip Steps 1–2 and resume Step 3 directly.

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

Note the base it prints as `<base>`. Unless already read this task or blinded, also run `python3 ~/.claude/scripts/tools/toolkit_brief.py`. Keep the weekly notes to yourself; continue on empty output or error. Then run, in one response:

```bash
python3 ~/.claude/scripts/code/concentration.py <base>
python3 ~/.claude/scripts/code/phase_change_file.py --branch <base>
```

plus two branch hygiene checks on `<base>...HEAD`: (a) grep branch-touched doc files for stale merge-blocking placeholders (`pending.*(gate|phase|run)|TBD|TODO|FIXME`), and (b) list any newly added ticket-named one-off scripts under `scripts/` or `bin/` (`*<ticket-id>*`).

`concentration.py` counts commits only, so commit the last feature phase first. Keep both concentration counts and the `Diff split:` line for the recap; when it prints `TRIGGERED` or a `Collapse pass:` line, the recap's `Next:` line starts with that `/refactor simplify` run. Each `OVERSIZED:` and `TEST-FANOUT:` line, and each hygiene hit, is a finding for Step 3.

If the branch change-note check exits nonzero, stop and report its output before dispatching reviewers.

The ticket's ACs are always in scope, plan or no plan. Never check them yourself in place of plan-verifier.

For a ticket-only run with no task dir: GitHub issues pass directly as `<criteria>` (each as its url or `owner/name#n`, space-separated) with no `00-ticket.md` written into the repo; any other ticket is fetched per `~/.claude/skills/_shared/jira-ticket.md` into `00-ticket.md` in the folder `bash ~/.claude/scripts/tools/resolve-task-dir.sh --branch-home` prints, and that folder is the task dir and the loop's `<criteria>`.

When the repo's CLAUDE.md or the lane brief says `merge_gate.py` lands this branch, run `python3 ~/.claude/scripts/tools/lane_check.py .` here, and again before Step 6 if the branch changed since. A `settled` failure is an ask: never write its `asked` line without a ruling. Any other `FAIL` except `excluded` is a blocking finding for Step 3. One still failing before Step 6 is an open item that stops cleanup. List the `excluded` files in the recap for the orchestrating session to read.

## Step 2: the structure reviewer

Run `python3 ~/.claude/scripts/lib/close_state.py preflight . --base <base>` using the branch-exit check environment (no plan). Stop before dispatch on refusal.

Send one `Agent` call. Omit `model`. It reports and does not edit. The test reviewer runs in Step 4's review loop, which gives it the test-intent scope at branch exit.

1. `smell-reviewer` — the finder prompt `branch-prep` printed, verbatim. Every finding carries `file:line`, and duplication names the sibling's `file:line`. A cast or `?? default` papering a fixable wide type is a finding.

While it runs, read the diff yourself for a surprise it is not placed to see (a behavior change, a dropped case, a cross-file break) and note each as a finding.

## Step 3: one fix coder (blocking items only)

Merge the smell report, the hygiene and concentration findings and your own findings into one list, deduplicated by file and line. Each item keeps its file, line, source and proposed change. Split it into **blocking** (for the coder) and **non-blocking** (deferred):

- **Blocking (goes to the coder):** items that grade must-fix by the Severity section of `~/.claude/skills/_shared/reviewer/core.md` and the Pack rules of the matching file in `~/.claude/skills/_shared/reviewer/packs/` (a reviewer's `[blocker]`, or your own finding by the same ladder), plus confirmed duplicate implementations of the same behavior that can be consolidated without changing a public contract or resolving a design ask (cite both sites and reuse one implementation, even when the copies agree). Any test an item asks for must meet the core's impact bar with no existing test catching it; never a private helper or verbatim wording/markdown test.
- **Non-blocking (deferred, not dispatched to the coder):** every remaining should-fix and nit item, out-of-bar test requests, feature creep, `OVERSIZED`/`TEST-FANOUT` cleanups, and `REQUIRES-MUTATION` culls. Log them as deferred in Step 5 and list them under `Deferred findings` in Step 6; never file a follow-up ticket unasked.

Before dispatch and on each reply, apply **Tradeoff decisions** in `~/.claude/skills/code/SKILL.md` to the findings, `OPEN QUESTIONS` and plan impacts. Reserve ticket AC changes and required approvals for the user. Take other authorized blocking proposals; defer non-blocking asks.

Give each coder the Step 5 tradeoff instruction and, with a plan, its terms per `~/.claude/skills/_shared/review-loop.md`. On error stop before dispatch.

Dispatch `coder` once for authorized blocking fixes, skipping an empty list. Split into two sequential dispatches only above **12 items** or **8 files**. Each coder tests its changed files. Exclude work dependent on a pending decision from both dispatches.

If decisions remain, stop before Step 4 with each open finding, completed work and failing checks. On resume recheck the current diff; dispatch only authorized outstanding work. Leave unanswered findings open. Pass outstanding check failures, including those from before a ruling, to Step 4 as caller notes.

## Step 4: the review loop over the whole branch

`<repo>` is the repo root, and `<criteria>` is the ticket, task dir or plan resolved in Step 1 or supplied by the caller. Make no repo edit until the loop ends.

- **Outside a `code-fork`:** never delegate to a general-purpose agent. Write any caller notes (such as unresolved Step 3 check failures) to `<run folder>/close-review-notes.txt`, then invoke the Skill tool with skill `review-run` and one `key=value` per line: `repo=<repo>`, `base=<base>`, `scope=branch-exit`, `close_check=true`, `lane=verify`, `state=<run folder>/close-review-loop.md`, and when set `plan=<plan>`, `criteria=<criteria>`, `ci_gate=<run>`, `notes=<run folder>/close-review-notes.txt`, plus any `HELPER TRIAL:` lines from the finder and coders (caller observations, never notes).
- **Inside a `code-fork` (a `/code` Close pass):** follow `~/.claude/skills/_shared/fork-runner.md` § Moving an earlier run's files aside with `close-review-loop.md`, and name each file it moved in the recap. Then run `~/.claude/skills/_shared/review-loop.md` inline with those same inputs.

Read the loop's result and act. Outside a `code-fork`, when the Skill result is a `Stop written: <path>` line, read that file. With any other reply, the reply is the result: never read an older `close-review-stop.md`. Inside a `code-fork` it is the loop's own result block.

- `action: ask`: stop before Step 5, put the asks, blockers and failed checks to the user, and outside a `code-fork` end with `To go on: /close-branch resume <your ruling>`. On resume, outside a `code-fork` invoke the Skill tool with skill `review-run` and args `resume state=<run folder>/close-review-loop.md <rulings>`; inside a `code-fork` go inline to `~/.claude/skills/_shared/review-loop.md` Step 6 with the rulings. Leave the saved state untouched until Step 6 checks the tree. With a plan, record the rulings in `03-decisions.md` or `## Plan Deviations` after resuming that tree.
- A blocker, a failing check, an open finding or a criteria gap: put it under Open items and stop before cleanup.
- Keep `reviewed_tree`, `credit` and the exact `credit_command` from **The result** for Step 7. For a user close, a credit refusal is not an open item or a reason to stop.
- `waiting_for_ci` other than `none`: list each line under Open items as waiting for CI, and go on to Step 7.
- `strays` other than `none`: list each line in the recap.
- `criteria` of `NA`: not a pass; surface it to the user.
- `criteria` deferred rows: list each row in the recap.
- `criteria` `unchecked` rows: list each one in the recap as not checked here, with who checks it. Never count it as passed. It does not stop cleanup.

## Step 5: log the smell review

Log the smell-reviewer's run per `~/.claude/skills/_shared/refactor-rows.md`: the run row `branch-prep` printed and one finding row per smell-reviewer finding. Log every non-smell finding deferred in Step 3 (hygiene, concentration, or surprise read) with `scope=branch-exit`, `gate=branch-exit`, `actioned=deferred`, its `level`, and its `desc=-` heredoc so `deferred_findings.py` sees every deferred finding. Then go on to Step 6.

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

Write the recap below to `<run folder>/close-recap.md` (`git rev-parse --path-format=absolute --git-path code-phase`) with the Write tool, then print it. Assemble it from what you already hold; never dispatch an agent for it and never re-read code for it:

```
## Branch recap — <repo> @ <branch>

<Lead with the result in ordinary use or the practical limit that matters most. Trace the main behavior path and link the code or doc to read first.>

<From the existing surprise read and review evidence, surface any material mismatch with a reasonable expectation, even if intentional. Give the trigger, who is affected, the consequence, any workaround and file:line evidence. Distinguish verified outcomes from open questions and intended trade-offs from defects. Omit if none.>

<Report material changes to test expectations and why, separately from review or verification gaps. Omit if none.>

### Change map                    (from git diff --stat)
### Close pass                    (findings by reviewer: fixed / shown wrong / deferred / ask; the loop's rounds, check, each close-run exception with its written reason, from `close_commands.py show --base <base>`, never as a pass, and criteria result, with each `no-test` AC and its reason, or `no-test: none`; credit recorded/not recorded; deferred close-pass rows)
### Helper search                 (the loop’s combined HELPER TRIAL: line, if any; not findings)
### Criteria changes              (each sign-off line rg printed: the AC, what changed, who signed, when)
### Not checked here              (each `unchecked` item and who checks it: CI or a person; or "none")
### Files cleanup deletes         (the plan folder, and by name each file still in `extra_files`; or "none")
### Concentration                 (paste concentration.py's Concentration gate: and Diff split: lines verbatim, including any TRIGGERED or OVERSIZED: verdict)
### Deferred findings             (deferred_findings.py's line as printed, or each row triaged fixed / stale / carried)
### Companion branches            (<repo>@<branch> — <PR url, or "no PR", or "not pushed">; or "none")
### Smoke-test checklist          (concrete verification steps from the loop's criteria checklist and every human-only item — no empty section or <model> placeholders)
### Open items                    (asks and blockers only; when should-fix items were deferred, add one line offering "fix now" or "file follow-up" — never file unasked)
### Still unstaged                (from stage.mjs, blast-radius order)

Next: <the local completion action from Step 7>
```

Build Criteria changes from the `rg` output only. A sign-off that another session wrote, not the user, is listed as `not the user's sign-off: the AC stands`. Write `none` only when `rg` printed no line. Any report that says whether an AC was cut or narrowed, the hand-back included, repeats this section.

For an interactive `/code` Close pass, return here with the recap and Step 7 inputs (repo, base, plan, task folder or `--no-task` confirmation if used, criteria, reviewed tree, credit outcome and command). The main session runs Step 7; there is no phase tick.

## Step 7: commit and guarded cleanup

- **User close:** Obtain the existing approval after the recap, before any local commit or deletion. Read CI status for the reviewed commit with `gh run list --branch <branch> --json headSha,status,conclusion`. Report it as information, without asking the user to wait, push, or open a PR. If CI is green and the current tree still matches `reviewed_tree`, rerun `credit_command` when credit is not recorded. Do not delay local completion for credit.
- **Autonomous lane:** Before publishing, confirm the commit's `git rev-parse <commit>^{tree}` equals `reviewed_tree`. Publish that commit if CI needs it under existing authority; do not integrate remote changes. If the verifier recorded its reply before the work was committed, re-record the saved reply using the Step 8 command while its criteria sources still exist. Wait for green CI covering that commit, then retry `credit_command` if it has no credit. Stop without cleanup if CI or credit fails. Before writing closing evidence and ticking, rerun the review loop's snapshot command and stop unless it still matches `reviewed_tree`.

When the loop hands back a `waiting_for_ci` line, settle it by § Proof from CI in `~/.claude/skills/_shared/review-loop.md` before `credit_command` or `prepare-cleanup`: both refuse while a row or item waits. An autonomous lane publishes the reviewed commit first, under its existing authority. In a user close with no push authority, first settle each line whose job has already run on the reviewed code. If a needed job has not run yet, say that the close is waiting for CI and what it waits for, and stop. Never call it passed.

For an autonomous tick, first read and keep the ADR decision with `python3 ~/.claude/scripts/lib/close_state.py check-plan . --plan <plan>`. Stop on refusal. Write only evidence and tick marks in the selected plan before deletion. In a `/code` Close pass, return the recap, Step 7 inputs, pre-tick ADR decision and recorded credit to the caller for its existing evidence and tick step. The caller continues below only after the tick succeeds.

From the same branch checkout, before drafting or deleting, run `python3 ~/.claude/scripts/lib/close_state.py prepare-cleanup . --reviewed-tree <reviewed_tree> --base <base>` with `--plan <absolute plan file>` and `--task-dir <absolute task folder>` when resolved in Step 1. If Step 1 used `--no-task` and no task was added, pass it again. After an autonomous tick, add `--after-tick --reviewed-adr <pre-tick yes|no>`. The guard permits differences only in the selected plan file and refuses a changed ADR decision. It also refuses while a plan item lacks a finished run, a verdict or a needed reason on this code, and names each one; go back to the loop's Step 8. A commit, a plan tick or a note keeps the records. Use only the returned `task_dir`; stop on refusal. Commit any reviewed changes and approved cleanup, without adding unrelated changes.

If `prepare-cleanup` returns an `extra_files` name the recap did not list, stop: add it to the recap and print it again, and for a user close get the approval again. An autonomous lane does this too. Pass `--extra-file <name>` for each listed file to the command below.

After an autonomous tick in a plan git tracks, commit the ticked plan before the command below.

- `adr: yes`: run `/adr close <task_dir>` (omit the path only when `task_dir` is null). Give it the selected plan, reviewed branch base, ticket source and the listed extra files. Commit the checked ADR and any guarded deletion.
- `adr: no`: with a returned folder run `python3 ~/.claude/skills/adr/scripts/adr_flow.py cleanup-close --task-dir <task_dir> [--extra-file <name>]...`, then commit the deletion if tracked. Without a folder, skip deletion.

Do not delete by hand after a refusal. Run `python3 ~/.claude/scripts/lib/close_state.py done .` with `--adr <committed ADR path>` for `adr: yes`. Report done only from its `action: done` and committed boundary.

## What NOT to do

- Never edit code or tests yourself; the Step 3 coder does.
- Never commit or delete the plan folder before the user approves after reading the recap (except an autonomous lane with go-ahead).
- Never trust `Phase Status` checkboxes.

## Arguments

$ARGUMENTS
