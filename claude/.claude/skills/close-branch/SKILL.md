---
name: close-branch
description: Close a finished branch once with branch review, criteria, and cleanup. Use for "close the branch", "/close-branch", and the plan's Close pass. Route later committed corrections to addendum review.
allowed-tools: [Bash, Read, Write, Edit, Glob, Grep, LSP, Agent, SendMessage, AskUserQuestion, Skill]
---

# Close branch

Run by the main session. Reviewers never edit.

Where this file names the review loop, it means the parts of `~/.claude/skills/_shared/review-loop.md` that this prints. Run it before Step 2, and again on a resume or after a compaction. Read the whole file only when a part named below is not in the output:

```bash
sed -n -e '/^Build `<notes>`/,/^## Step 1/p' -e '/^## Step 3/,/^## Step 5/p' -e '/^After the pass, run/,/^With a plan file/p' -e '/^1\. \*\*Format/,/^4\. \*\*Checks/p' -e '/^## Rows/,/^## The result/p' ~/.claude/skills/_shared/review-loop.md
```

## Step 1: scripts first

Run `python3 ~/.claude/scripts/lib/close_state.py status .` in the branch checkout before resolving a plan or dispatching reviewers. On `stop`, report the reason and stop; never fall back to a full review. Route by `action`:

- `done`: report the branch already done at `commit` and stop.
- `addendum`: run `/review base=<base>` on the committed delta. Report it as an addendum, without a close check or credit requirement. Stop after its result; the original done commit stays the base.
- `close`: continue below.

`<repo>` is the branch checkout's absolute root. `<run folder>` is `git -C '<repo>' rev-parse --path-format=absolute --git-path code-phase` (create with `mkdir -p` before writing).

When `$ARGUMENTS` starts with `resume`, read `<run folder>/close-review-loop.md` and restore its inputs in place of Steps 1 and 2. Take Step 2's snapshot: unless it equals the saved `ask_tree`, stop, name the paths of `git diff --name-only <ask_tree> <new tree>`, and ask for a fresh close. Then apply only the rulings the user gave (typed, or listed by `python3 ~/.claude/scripts/code/phase_rulings.py list <repo> --by user`), record them in `<state>` and, with a plan, in `03-decisions.md` or `## Plan Deviations`. Leave each unanswered ask held, and go on at Step 3.

Run `python3 ~/.claude/scripts/lib/close_state.py resolve-task .`, with `--task-dir <exact folder>` when supplied and `--plan <plan file>` when supplied. If the caller names a plan, pass its folder as `--task-dir`.

- If the resolver found no match and the caller confirms no associated task, retry with `--no-task` instead of choosing an unrelated folder.
- On any other `stop`, resolve the exact folder before proceeding; a legacy plan needs a deletable folder under `docs/plans`.

Only a null `task_dir` means there is no folder to clean up. Keep the returned plan, exact folder and original criteria target through cleanup.

`extra_files` lists the files in the task folder that are not plan files. Before Step 2, move each one worth keeping out of the folder with `git mv`, unchanged, and commit. Step 6 names the rest.

When the task dir has a `00-ticket.md`, first refetch the ticket per `~/.claude/skills/_shared/jira-ticket.md` and rewrite that file's `## Comments` section from it. When git tracks the file, commit the refreshed copy right away, before the review. When the task dir holds `prior-work.md`, run `/escape prod`.

From the repo root, with `--base <ref>` when the caller supplied `base=<ref>`, run:

```bash
python3 ~/.claude/skills/refactor/scripts/refactor_flow.py branch-prep
```

Note the base it prints as `<base>`, and keep the reviewer prompt and row it prints. Ignore its `NEXT:` line. Then run two branch hygiene checks on `<base>...HEAD`: (a) grep branch-touched doc files for stale merge-blocking placeholders (`pending.*(gate|phase|run)|TBD|TODO|FIXME`), and (b) list any newly added ticket-named one-off scripts under `scripts/` or `bin/` (`*<ticket-id>*`).

The ticket's ACs are always in scope, plan or no plan. `<criteria>` is the ticket, task dir or plan resolved here or named by the caller.

For a ticket-only run with no task dir: GitHub issues pass directly as `<criteria>` (each as its url or `owner/name#n`, space-separated) with no `00-ticket.md` written into the repo; any other ticket is fetched per `~/.claude/skills/_shared/jira-ticket.md` into `00-ticket.md` in the folder `bash ~/.claude/scripts/tools/resolve-task-dir.sh --branch-home` prints, and that folder is the task dir and `<criteria>`.

When the repo's CLAUDE.md or the lane brief says `merge_gate.py` lands this branch, run `python3 ~/.claude/scripts/tools/lane_check.py .` here, and again before Step 6 if the branch changed since. A `settled` failure is an ask: never write its `asked` line without a ruling. Any other `FAIL` except `excluded` is a blocking finding for Step 3. One still failing before Step 6 is an open item that stops cleanup. List the `excluded` files in the last message.

## Step 2: first review, all at once on a frozen tree

1. Run `python3 ~/.claude/scripts/lib/close_state.py preflight . --base <base>`. Stop before dispatch on refusal.
2. Run `python3 ~/.claude/scripts/code/write_stop.py --start close-review-loop.md --repo '<repo>'` and name each file it moved in the last message. `<state>` is `<run folder>/close-review-loop.md`. Start its findings, status `open`, with a copy of each point under `Still uncertain:`, each unanswered ask and each check only a person can do in `<run folder>/stop.md`, and, from a list of this task that was just moved, each line still `open` or `fix` and each `ask` without a ruling. When `stop.md` is missing or of another task, say so in the last message. Write it after every step: `<base>`, plan, task folder, criteria, the reviewers sent, each finding with its status (`open`, `fix`, `ask`, `advisory`, `fixed`, `skipped: <reason>`, `rejected: <reason>`, `deferred: <reason>`), each ruling with who and when, each check result, each stray, and each unread file with its reviewer.
3. Take the **snapshot**: `python3 ~/.claude/scripts/lib/worktree_snapshot.py` from `<repo>` prints the tree id of all work, untracked files included. Keep it as `<first tree>`. Save it in `<state>` as `reviewed_through` once every report below is in. Edit nothing until then.
4. Send these in ONE message, with no `model`, each but plan-verifier with the `open` points of `<state>` to confirm or disprove. Give a text that must arrive word for word in the prompt, or as the path of a file that holds it:
   - `code-reviewer`: the prompt of `~/.claude/skills/_shared/review-loop.md` § Step 3 for `branch-exit`, both lenses as two angles, over every changed file, with `Ticket criteria:` and the ticket's criteria and comment rulings word for word, the run notes, and the repo's test and scope limits. Add this block:

     ```
     This is also the security review. For each rule the branch adds or changes about who may see or do something, or
     what a record may hold, list every route to that record: screens, API reads and writes, data in and out, documents and
     messages, admin and history, background jobs, unchanged files included. Say for each route whether the rule
     holds there, with file:line. A route that skips the rule is a finding.
     Also name each changed path whose failure would do real harm and that no test covers, AC or not.
     End with `Not read:` and each changed or high-risk file you did not read in full, or `Not read: none`.
     ```

   - `smell-reviewer`: the prompt `branch-prep` printed, word for word, then: `Also judge the branch against each line of ~/.claude/skills/coder-core/quality-read.md.`
   - `docs-reviewer`, only when the branch changes an API, a config, a command or a doc: the same review-loop prompt.
   - `domain-language-reviewer`, only when the repo tracks a glossary: the same review-loop prompt.
   - `plan-verifier`, with criteria: this prompt. Never check the criteria yourself in its place. Keep its agent id and each verdict in `<state>`.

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
5. While they run, read the diff yourself for a behavior change, a dropped case or a cross-file break. Run nothing that rewrites files.
6. Wait for every report. Then take the snapshot again. When it is not `<first tree>`, name the changed files from `git diff --name-only <first tree> <new tree>` and stop.

## Step 3: triage, then one batch of fixes

**Collect.** Check each reviewer report as § Step 4 of the review loop says (read in part, labels, merging). Add to the list in `<state>` every finding, criteria gap, weak or weakened test, hygiene hit, and your own findings. A problem that a report mentions only in prose is a finding too. Grade ungraded ones by the Severity section of `~/.claude/skills/_shared/reviewer/core.md` and its packs.

**Decide before any edit.** Give every line of the list one end:

- **The user decides** (`ask`): a change to a ticket AC, a criterion left broken, a product or scope choice, `CLAUDE.md`, `CLAUDE.local.md`, `AGENTS.md` or `settings.json`, a dependency, whatever **Tradeoff decisions** in `~/.claude/skills/code/SKILL.md` holds, and any fix that gives or takes access to see, change or delete something where no AC asks for it.
- **You decide** the rest: `fix`, or `rejected` only when the claim is wrong or the choice is contained and you can defend it. Never reject a must-fix for its cost.
- **An open point, or a problem that breaks a criterion**, whoever found it, you included, ends as `fix`, as `rejected` with the code or test that shows it harmless, or as an `ask` that says what goes wrong for a user and names any criterion it breaks. Never deferred, "as before the branch", a known limit or a side note; what only CI can show is an `ask` that names the job.
- **Deferred:** nits, and tests that miss the core's impact bar. File no ticket unasked.

**An ask stops the close** when its answer can change behavior, a check or a criterion, unless a phase stop already asked it and it is not under **The user decides**. Any other ask (a username in a release note) keeps its placeholder and goes into the last message.

For an ask that stops it, hold the finding and every fix that depends on the answer. Fix the rest and take it through Step 4. Then stop before Step 5: save the snapshot as `ask_tree` in `<state>`, put every ask in one list with its context, what waits on it and your recommendation, and end with `To go on: /close-branch resume <your ruling>`. When nothing can be fixed without the answers, stop at once. A lane puts the list to its orchestrating session.

**Fix the batch.** You make the edits, by `~/.claude/skills/coder-core/SKILL.md` § Fixing a review finding and § Tests are yours. With a plan, first run `python3 ~/.claude/scripts/lib/domain_language.py '<plan>'` and follow the word rulings it prints. Take the snapshot before and after: they are `<pre-pass tree>` and `<after-pass tree>`, in place of the loop's own tree commands. Touch only what a finding asks for, at every site with the same defect, and update every caller. A new question goes back to **Decide before any edit**.

**Check the batch** with the review loop's § Step 5 list, items 1 to 3: format, strays, guards. Read your own diff once against `~/.claude/skills/coder-core/quality-read.md` and fix what it shows. Run no test, lint or type check here, except the query plan of a changed query: they run once, in Step 5. A removed lock or transaction, or a gutted change, stops the close.

## Step 4: independent review of the fixes

This is round 2 of 2, a resume included. Send it only when one of these holds, and record in `<state>` which, or that it was skipped:

- The fixes include a security, correctness or bug finding. Judge that yourself from what the finding says, whoever found it.
- A file that a reviewer left unread, whole or in part, has not been read since.

Send one fresh `code-reviewer` and no other reviewer, for any unread file too, with the review loop's § Step 3 prompt and the Step 2 block:

- `owned files:` is every changed file of the branch and each unread file. When only unread files call for the round, it is those.
- `prior findings:` has each status. After a fix, save `git diff <reviewed_through> <after-pass tree>` to `<run folder>/fix.diff` and give its path as the fix diff.
- It also reads every caller of what the fixes changed, and every route of each access, deletion, money or stored-data rule they touch.

Cost and time never narrow this read: when a limit is close, stop and tell the user what is unread.

Take what it finds through Step 3 once more; nothing reviews those fixes. Never run or offer a third review: list what is still open in the last message.

Before Step 5, reread every report and `<state>`: a problem that is still `open` or `fix` there, or not in it, goes back to Step 3.

## Step 5: criteria, then the checks

1. **Criteria.** With criteria, continue the same `plan-verifier` with SendMessage: `recheck`, the head, each criterion not yet met, each whose code or tests changed since its answer, every item not fixed or disproved, asked and ruled ones too, with each criterion it breaks (not met without the user's sign-off), the tests the fixes changed, and the plan's Manual Verification items. When it cannot be reached, send a new one the Step 2 prompt plus that message. Ask once more for one its answer skips. Fix what is not met by Step 3, then have it recheck that and the Manual Verification items; when round 2 has not run, those fixes go through Step 4.
2. **Checks, once, last.** Run the tests, lint and type checks of the parts `git diff --name-only <base>` shows, with the commands the repo documents (CLAUDE.md, README, package scripts, CI workflow), and each plan Automated Verification command those do not already cover. A repo with CI workflow files has CI: never run a whole suite there. Narrow a command that would, a plan's included, to the changed parts, and report the whole suite as left to CI. In a repo without any CI, run the whole suite once. A command answered from a cache counts as run; never clear or move a cache. Write the output to `<run folder>/close-check.log`. Fix a failure the branch caused and rerun only the command that failed. Call a failure older than the branch only after the same test fails on a copy of the base.
3. **Credit.** Take the snapshot as `reviewed_tree`. Write the credit row only when the checks of the changed parts pass, no must-fix finding is open, no criterion is unmet and no file is still unread:
   `python3 ~/.claude/scripts/review/loop_credit.py record '<repo>' --base <base> --scope branch-exit --reviewers <each reviewer sent, without plan-verifier>`.
   A part only a person can check is unmet until the user says it passed (typed, or listed by `phase_rulings.py list '<repo>' --by user`): then record that in `<state>` and, with the snapshot still `reviewed_tree`, write the row. A lane sends the check to its orchestrating session and waits here.
4. **Rows.** Write the review loop's § Rows with `lane=verify scope=branch-exit`, `iter=1` for Step 2 and `iter=2` for Step 4. Each gap plan-verifier found gets a finding row with `gate=plan-verifier`. The `smell-reviewer` run uses the row `branch-prep` printed, per `~/.claude/skills/_shared/refactor-rows.md`. Log each deferred finding with `scope=branch-exit gate=branch-exit actioned=deferred`.

## Step 6: walk and last message

**Walk the change** as `~/.claude/skills/_shared/walk.md` says.

Print the last message:

- **Findings:** each line of the list in `<state>`, with what happened to it: fixed, shown wrong and by what, ruled to stay (a should-fix with its reason), deferred, still open, or an ask.
- **Criteria:** each as plan-verifier last answered it. What only a person can check stays open: say how to check it. Start no work on it after the commit. An overridden one names who signed and when; a sign-off another session wrote is `not the user's sign-off: the AC stands`.
- **Checks:** each command and its result, and whether credit was recorded, or why not.
- **Not reviewed:** each file still unread, and by which reviewer, and the fixes no reviewer read; or none.
- **Files cleanup deletes:** the plan folder, and by name each file in `extra_files`; or none.

`Next:` the local completion action from Step 7.

Only an autonomous lane writes evidence or ticks its Close pass, in Step 7.

## Step 7: commit and guarded cleanup

- **User close:** Never commit or delete anything before the user approves, after the last message. When the branch is pushed, read CI status for the reviewed commit with `gh run list --branch <branch> --json headSha,status,conclusion` and report it. Never ask the user to wait, push, or open a PR.
- **Autonomous lane:** Before publishing, confirm the commit's `git rev-parse <commit>^{tree}` equals `reviewed_tree`. Publish that commit if CI needs it under existing authority; do not integrate remote changes. Wait for green CI covering that commit. Stop without cleanup if CI fails. Before writing closing evidence and ticking, take the snapshot again and stop unless it still matches `reviewed_tree`.

A user close never runs `check-plan`, never asks about an ADR and never adds an ADR line to the plan: `prepare-cleanup` reads the plan's line, else the repo's setting, else says no.

For an autonomous tick, first read and keep the ADR decision with `python3 ~/.claude/scripts/lib/close_state.py check-plan . --plan <plan>`. Stop on refusal. Then, with credit recorded and before `prepare-cleanup`, tick each open Success Criteria box of the Close pass whose check passed, with one evidence line under it, and tick its `## Phase Status` line, all with a plain Edit. Write only evidence and tick marks in the selected plan before deletion.

From the same branch checkout, before drafting or deleting, run `python3 ~/.claude/scripts/lib/close_state.py prepare-cleanup . --reviewed-tree <reviewed_tree>` with `--plan <absolute plan file>` and `--task-dir <absolute task folder>` when resolved in Step 1. If Step 1 used `--no-task` and no task was added, pass it again. After an autonomous tick, add `--after-tick --reviewed-adr <pre-tick yes|no>`. The guard permits differences only in the selected plan file and refuses a changed ADR decision. Use only the returned `task_dir`; stop on refusal. Commit only reviewed changes and approved cleanup.

If `prepare-cleanup` returns an `extra_files` name the last message did not list, stop: add it and print it again, and for a user close get the approval again. A lane too. Pass `--extra-file <name>` for each listed file to the command below.

After an autonomous tick in a plan git tracks, commit the ticked plan before the command below.

- `adr: yes`: run `/adr close <task_dir>` (omit the path only when `task_dir` is null). Give it the selected plan, reviewed branch base, ticket source and the listed extra files. Commit the checked ADR and any guarded deletion, and name the ADR in one line to the user.
- `adr: no`: with a returned folder run `python3 ~/.claude/skills/adr/scripts/adr_flow.py cleanup-close --task-dir <task_dir> [--extra-file <name>]...`, then commit the deletion if tracked. Without a folder, skip deletion.

Do not delete by hand after a refusal. Run `python3 ~/.claude/scripts/lib/close_state.py done .` with `--adr <committed ADR path>` for `adr: yes`. Report done only from its `action: done` and committed boundary.

## What NOT to do

- Never edit while a reviewer reads, and never give a reviewer your own view of what it should find beyond the open points.
- Never let an earlier check stand for a later tree.

## Arguments

$ARGUMENTS
