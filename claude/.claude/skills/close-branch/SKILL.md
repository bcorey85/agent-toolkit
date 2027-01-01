---
name: close-branch
description: Close a finished branch once with branch review, criteria, and cleanup. Use for "close the branch", "/close-branch", and the plan's Close pass. Route later committed corrections to addendum review.
allowed-tools: [Bash, Read, Write, Edit, Glob, Grep, LSP, Agent, SendMessage, AskUserQuestion, Skill, mcp__jira__getJiraIssue, mcp__jira__getAccessibleAtlassianResources]
---

# Close branch

You lead. Reviewers never edit; don't edit during review or prime them beyond the open points.

At each wait write `<run folder>/close-review-stop.md` with `Waiting: yes` per `~/.claude/skills/code/SKILL.md` § Phase end (`close` for commit and cleanup approval, otherwise `hold`), `Task: <this task>` and the question. On any reply ending the wait, even refusal, change only `yes` to `no`. Check every write with `waiting-stops --check '<run folder>/close-review-stop.md'`.
"The review loop" below means the parts of `~/.claude/skills/_shared/review-loop.md` that this prints. Run it before Step 2, on a resume and after a compaction. Read the whole file only when a named part is missing:

```bash
sed -n -e '/^Build `<notes>`/,/^## Step 1/p' -e '/^## Step 3/,/^## Step 5/p' -e '/^After the pass, run/,/^With a plan file/p' -e '/^1\. \*\*Format/,/^4\. \*\*Checks/p' -e '/^## Rows/,/^## The result/p' ~/.claude/skills/_shared/review-loop.md
```

## Step 1: scripts first

Run `python3 ~/.claude/scripts/lib/close_state.py status .` in the checkout. On `stop`, give the reason and stop. Follow `action`; never default to a full review:

- `done`: report the branch already done at `commit` and stop.
- `addendum`: run `/review base=<base>` (it reads uncommitted changes too), report it as an addendum, without a close check or credit, and stop. The original done commit stays the base.
- `close`: go on.

`<repo>` is the checkout's absolute root. `<run folder>` is `git -C '<repo>' rev-parse --path-format=absolute --git-path code-phase` (create it with `mkdir -p`). `<state>` is `<run folder>/close-review-loop.md`.

**Resume.** When `$ARGUMENTS` starts with `resume`, restore the inputs from `<state>` in place of Steps 1 and 2. On another branch than the saved `ask_branch`, stop and record nothing; else record the user's answers as the review loop says. Take Step 2's snapshot: unless it equals the saved `ask_tree` and `<state>` holds `reviewed_through`, stop, name the paths of `git diff --name-only <ask_tree> <new tree>`, and ask for a fresh close. Apply only the rulings the user gave <!-- user-rulings -->(typed, or listed by `python3 ~/.claude/scripts/code/phase_rulings.py list '<repo>' --by user`)<!-- /user-rulings -->. Record them in `<state>` and, with a plan, in `03-decisions.md` or `## Plan Deviations`. Leave each unanswered ask held, and go on at Step 3.

**Task.** Run `python3 ~/.claude/scripts/lib/close_state.py resolve-task .`, with `--plan <plan file>` and `--task-dir <exact folder>` when supplied; a named plan's folder is its `--task-dir`.

- No match, and the caller confirms no task: retry with `--no-task`. Never choose an unrelated folder.
- Any other `stop`: resolve the exact folder first; a legacy plan needs a deletable folder under `docs/plans`.

When the user sends this task straight from a phase stop to close, mark that stop answered as `~/.claude/skills/code/SKILL.md` § Phase end says.
Keep the returned plan, folder and criteria target through cleanup. Only a null `task_dir` means no folder to clean up. `extra_files` are the folder's files that are not plan files: move each one worth keeping out with `git mv`, unchanged. A lane commits the move before Step 2, a user close in Step 7.

**Ticket.** With a `00-ticket.md` in the task dir, refetch the ticket from the source it names (Jira per `~/.claude/skills/_shared/jira-ticket.md`) and rewrite that file's `## Comments` section. When git tracks it, commit it at the same time as such a move. A ticket that only a local file or this folder holds has nothing to refetch: keep it as it is. With a `prior-work.md`, run `/escape prod`.

`<criteria>` is the ticket, task dir or plan resolved here or named by the caller; the ticket's ACs always count. For a ticket-only run with no task dir, pass GitHub issues as they are (each its url or `owner/name#n`, space-separated) and write no `00-ticket.md`. Fetch any other ticket per `jira-ticket.md` into `00-ticket.md` in the folder `bash ~/.claude/scripts/tools/resolve-task-dir.sh --branch-home` prints: that folder is then task dir and `<criteria>`.

**Base.** Run `python3 ~/.claude/skills/refactor/scripts/refactor_flow.py branch-prep` at root, adding `--base <ref>` for `base=<ref>`. Keep `<base>`, prompt and sweep. Ignore the `Run row:` line and `NEXT:`.

**Hygiene.** Seed Step 2 with `branch-prep`'s added TODOs in code and docs (actual gaps, not examples), plus this task's cases under NOT PROVEN YET and `# Untested` (`run-notes.txt`). Implement and verify, or get scope approval and show the separate ticket before removing the comment. Check changed docs on `<base>...HEAD` for `pending.*(gate|phase|run)|TBD|TODO|FIXME`, whole files, old lines too; list new `*<ticket-id>*` scripts under `scripts/` or `bin/`.

**Landing.** When the repo's CLAUDE.md or the lane brief says `merge_gate.py` lands this branch, run `python3 ~/.claude/scripts/tools/lane_check.py .` here, and again before Step 6 if the branch changed since. A `settled` failure is an ask: never write its `asked` line without a ruling. Any other `FAIL` except `excluded` is a blocking finding for Step 3; one still failing before Step 6 stays open and stops cleanup.

## Step 2: first review, all at once on a frozen tree

1. Run `python3 ~/.claude/scripts/lib/close_state.py preflight . --base <base>`. Stop on refusal.
2. Run `python3 ~/.claude/scripts/code/write_stop.py --start close-review-loop.md --repo '<repo>'`. Start the findings list in `<state>` with these, status `open`:
   - from `<run folder>/stop.md`, when it is of this task: each point under OPEN PROBLEMS and NOT PROVEN YET (without those headings, every limit, untested part or open point), each case under `# Untested` in `run-notes.txt`, each unanswered ask and each check only a person can do;
   - from a list of this task that was just moved: each line still `open` or `fix`, and each `ask` without a ruling.

   Write `<state>` after every step: `<base>`, plan, task folder, criteria, the reviewers sent, each finding with its status (`open`, `fix`, `ask`, `advisory`, `fixed`, `skipped: <reason>`, `rejected: <reason>`, `deferred: <reason>`, `reported`, or the end that Step 3 gives an item of the two lists), each ruling with who and when, each check result, each stray, and each unread or partly read file with its reviewer.
3. Take the **snapshot**: `python3 ~/.claude/scripts/lib/worktree_snapshot.py` from `<repo>` prints the tree id of all work, untracked files included. Keep it as `<first tree>`. Edit nothing until every report is in.
4. Send these in ONE message, with no `model`. Give each, the copy-reviewer and the domain-language-reviewer apart, the loop's `Rulings of the user:` block, the `open` points of `<state>` to confirm or disprove (not plan-verifier), and `Ticket criteria:` with the ticket's criteria and comment rulings word for word. A word-for-word text goes in the prompt, or in a file by the review loop's § Step 3.
   - `bug-reviewer`: the review loop's § Step 3 prompt for `branch-exit`, both lenses as two angles, over every changed file, with the run notes, and the repo's test and scope limits. Add this block:

     ```
     This is also the security review. For each rule of your Step 4, list every route and say whether the rule holds
     there, with file:line. A route that skips the rule is a finding.
     Also name each ticket AC, or with no ticket each part of the request, whose happy path no test covers. Ask for no other test.
     End with `Not read:` (changed files whose whole diff you did not read) and `Read in part:` (other changed or high-risk files not read in full), or none.
     ```

   - `smell-reviewer`: the prompt `branch-prep` printed, word for word, then: `Also judge the branch against each line of ~/.claude/skills/coder-core/quality-read.md, but not 5, Names, and leave copies in app code to the copy-reviewer.`
   - `copy-reviewer` and `domain-language-reviewer`: only the prompt of the review loop's § Step 3 for these two.
   - `test-reviewer`, when the branch changes a test file or the task has criteria: the review loop's § Step 3 prompt with its `scope: cull` lines. A test that holds a wrong value in place comes first, then a weak assertion, then a cull.
   - `docs-reviewer`, only when the branch changes an API, a config, a command or a doc: the same review-loop prompt.
   - `plan-verifier`, with criteria or a `breakdown.md`: this prompt. Never check the criteria yourself in its place. Keep each verdict and its evidence in `<state>`.

     ```
     repo: <repo>
     head: <HEAD sha>
     ticket: <criteria label, or none (plan-only)>
     criteria owner: <session or plan, when Step 1's sources name one; else omit>
     plan: <plan or none>
     decision log: <task dir>/03-decisions.md (when present; read for sign-offs)
     diff scope: base <base>; `git diff <base>` covers committed and uncommitted changes
     criteria file: <acceptance-criteria.md, when present>
     page: <breakdown.md, when present>
     ```
5. While they run, read the diff yourself for a behavior change, a dropped case or a cross-file break. Run nothing that rewrites files.
6. With every report in, take the snapshot again. When it is not `<first tree>`, name the files of `git diff --name-only <first tree> <new tree>` and stop. Save it in `<state>` as `reviewed_through`.

## Step 3: triage, then one batch of fixes

**Collect.** Check each report as the review loop's § Step 4 says; a file still unread goes to Step 4 here. Add to the list every finding, criteria gap, weak or weakened test, hygiene hit and finding of your own. A problem that a report mentions only in prose counts too. Grade ungraded ones by <!-- graded-by -->the Severity section of `~/.claude/skills/_shared/reviewer/core.md` and the Pack rules of the matching file in `~/.claude/skills/_shared/reviewer/packs/`, or, for a copy in app code, a name or a word, by `~/.claude/skills/_shared/reviewer/copies-and-names.md`<!-- /graded-by -->.

**Decide before any edit.** Give every line of the list one end:

- **Who decides.** Read `~/.claude/skills/_shared/rules/who-rules.md`. A finding that the user already ruled on ends as the review loop's § Step 4 says. What the user decides is an `ask`; so is an AC left broken, an AC that the plan changed without the sign-off it needs, and whatever **Tradeoff decisions** in `~/.claude/skills/code/SKILL.md` holds. The rest is yours: `fix`, or `rejected` when the code shows the claim wrong; <!-- mutation-ask -->`reject` a `REQUIRES-MUTATION` ask and keep the test, unless a `mutation-tester` run settles it<!-- /mutation-ask -->.
- **An open point, or a problem that breaks an AC**, whoever found it, you included, ends as `fix`, as `rejected` with the code or test that shows it harmless, as `skipped` by a ruling of the user, or as an `ask` that says what goes wrong for a user and names any AC it breaks. Never deferred, "as before the branch", a known limit or a side note; what only CI can show is an `ask` that names the job. A defect that breaks no AC and that **Tradeoff decisions** leaves alone ends as `reported`, neither fix nor ask.
- **Deferred:** nits. File no ticket unasked. A missing test is a finding only for the happy path of a ticket AC, or with no ticket of the request: drop any other.

**The list of the copy-reviewer and the domain-language-reviewer.** Give each item a number in `<state>`. Every item gets one end:

- `fix`: the whole item, at every place it names and every other place that does the same.
- `ticket`: only when a sentence of the ticket or a ruling of the user fixes the word or the shape. Quote it, and fix the rest of the item. A plan is never such a sentence.
- `held`: the repeat rule in `coder.md` counts more than 5 files. It goes into the one ask.
- `ask`: its fix is the user's to decide.
- `apart`: two texts on the screen, or two limits. Name the change to one that must not reach the other.
- `untrue`: the code does not do what the item says. Cite the line.

A second version of a home on `breakdown.md` ends only as `fix`, `held` or `ask`, unless the user has ruled on it since. What that page keeps apart ends as `ticket`.
Before two texts on the screen become one, look for a change to one that must not reach the other. There is one → `apart`.
After a change of a name, search the whole repo for the old word, tests, docs and stored fields too. Change each use with that meaning, and list each one left with its reason.

**An ask stops the close** when its answer can change behavior, a check or an AC, unless a phase stop already asked it and it is not the user's to decide. Any other ask keeps its placeholder and goes into the last message.

For an ask that stops it, hold the finding and every fix that depends on the answer, and take the other fixes through Step 4. Stop before Step 5, or at once when nothing can be fixed: save the snapshot as `ask_tree` and the branch (detached: HEAD's id) as `ask_branch` in `<state>`, list every ask with its context, what waits on it and your recommendation, and end with `To go on: /close-branch resume <your ruling>`. A lane puts the list to its orchestrating session.

**Fix the batch.** You make the edits, by `~/.claude/skills/coder-core/SKILL.md` § Fixing a review finding and § Tests are yours. With a plan, first run `python3 ~/.claude/scripts/lib/domain_language.py '<plan>'` and follow its first line on which words bind. Take the snapshot before and after: they are `<pre-pass tree>` and `<after-pass tree>`, in place of the loop's own tree commands. Touch only what a finding asks for, its other sites included, and update every caller. An older decision record changes only as `~/.claude/skills/adr/adr-template.md` § Discipline allows. A new question goes back to **Decide before any edit**.

**Check the batch** with the review loop's § Step 5, items 1 to 3. A removed lock or transaction, or a gutted change, stops the close. Read your own diff once against `~/.claude/skills/coder-core/quality-read.md` and fix what it shows. Then, when Step 4 will send a reviewer, run the tests the fixes added or changed, those only and once, with the output in `<run folder>/close-check.log`, and fix what is red. Run no other test, lint or type check before Step 5, except the query plan of a changed query.

## Step 4: independent review of the fixes

This is round 2 of 2, a resume included. Send it only when one of these holds, and record which in `<state>`, or that it was skipped:

- The fixes include a security, correctness or bug finding. Judge by what the finding says, whoever found it.
- A diff a reviewer left unread has not been read since by one of its kind.

Take the snapshot and save it in `<state>` as `<second tree>`. Each file a reviewer left unread goes to a fresh one of its kind, with its Step 2 prompt and `Read only:` the file. For a security, correctness or bug fix send one fresh `bug-reviewer`, with the review loop's § Step 3 prompt and the Step 2 block:

- `owned files:` is every changed file of the branch.
- `prior findings:` has each status. After a fix, give the fix diff: `git diff <reviewed_through> <second tree>`, saved to `<run folder>/fix.diff`.
- It also reads every caller of what the fixes changed, and every route of each access, deletion, money or stored-data rule they touch.

Cost and time never narrow this read: when a limit is close, stop and tell the user what is unread.

Take what it finds through Step 3 once more. Nothing reviews those fixes: never run or offer a third review.

Before Step 5, reread every report and `<state>`: a problem that is still `open` or `fix` there, or not in it, goes back to Step 3.

## Step 5: criteria, then the checks

1. **Criteria.** With criteria or a page, send a fresh `plan-verifier` the Step 2 prompt, the verdicts with their evidence, the path of a fix diff up to the tree now, and:
   - `recheck` and the head;
   - each AC and page home not yet met, and each whose code or tests changed since its answer;
   - every item not fixed or disproved, asked and ruled ones too, with each AC it breaks (not met without the sign-off it needs);
   - the plan's Manual Verification items.

   Ask once more for one its answer skips. Fix what is not met by Step 3, and through Step 4 when round 2 has not run. Then send another for that and the Manual Verification items.
2. **Checks, once, last.** Run the tests, lint and type checks of the parts that `git diff --name-only <base>` and `git ls-files --others --exclude-standard` show, with the commands the repo documents (CLAUDE.md, README, package scripts, CI workflow), and each plan Automated Verification command those do not cover, a moved phase's (`- [-]`) apart.
   - Never run a whole suite. Narrow a command that would, a plan's included, to the changed parts. The last message says the suite is left to CI, or, in a repo without CI, that nobody ran it.
   - A cached answer counts as run; never clear or move a cache. So does a test Step 3 ran, when nothing changed since.
   - Add the output to `<run folder>/close-check.log`. Fix a failure the branch caused and rerun only the failed command. Call a failure older than the branch only after the same test fails on a copy of the base.
3. **Rows.** Write the review loop's § Rows with `lane=verify scope=branch-exit`: `iter=1 read_tree=<reviewed_through>` for Step 2, `iter=2 read_tree=<second tree>` for Step 4. Each gap plan-verifier found gets a finding row with `gate=plan-verifier`. The row of a deferred finding has `actioned=deferred`, of a reported one `actioned=none`, of an item that ended `held` `actioned=ask`, of a `ticket`, `apart` or `untrue` one `actioned=skipped_fp`, and keeps its reviewer as `gate`; one that no reviewer raised has `gate=branch-exit`.
4. **Credit**, after logging rows. Repeat Hygiene on the final tree with `branch-prep`; stop on scan failure, unresolved cases or added TODO comments. Snapshot as `reviewed_tree`. Credit only this checked tree, with changed-part checks passing, no open must-fix, unmet AC or unread file:
   `python3 ~/.claude/scripts/review/loop_credit.py record '<repo>' --base <base> --scope branch-exit --reviewers <each reviewer sent, without plan-verifier>`.
   A part only a person can check is unmet until the user says it passed (typed, or listed by `phase_rulings.py` as in Step 1). Then record that in `<state>` and, if the snapshot is still `reviewed_tree`, write the row. A lane sends the check to its orchestrating session and waits here.

## Step 6: walk and last message

**Walk the change** per `~/.claude/skills/_shared/walk.md`. Save the full parts below in `<state>` under `## Close report`. Send the final block on one screen (`~/.claude/display.md`), one row per label, ≤75 characters per row. For `Left in the code:`:

- One row each: what goes wrong, and for whom. Why and where stand in the report.
- Failed checks, criteria not met and the subjects of the asks come first, then the rest by harm.
- Never leave one out or join two. With more than 12, give one row to a group, with its number.
- A case that only a fake or the docs of an outside service showed, never the real service, gets a row: the case, and what goes wrong if the service acts otherwise. Several may share one row with their number and the service's name.

The parts of the report:

- **Findings:** each line of the list in `<state>`, with what happened to it: fixed, shown wrong and by what, ruled to stay (a should-fix with its reason), deferred, reported, still open, or an ask. Then each effect on a user that stays, also when its AC counts as met. Say if `stop.md` was missing or of another task.
- **Criteria:** each as plan-verifier last answered it. What only a person can check stays open: say how to check it, and start no work on it after the commit. An overridden one names who signed and when; where only the user could sign and did not, write `not the user's sign-off: the AC stands`.
- **Checks:** each command and its result, and whether credit was recorded, or why not. Then each case never seen on the real outside service, and what stood in for it.
- **Not reviewed:** each file unread or read in part, by which reviewer, and the fixes no reviewer read; or none.
- **Files:** what cleanup deletes (the plan folder, and each of `extra_files` by name; or none), each file `write_stop.py` moved, and the `excluded` files of `lane_check.py`.

```
**<Ready to commit, or not finished and why>.** <criteria met, of all; credit recorded, or why not; a missing `stop.md`>
**Findings:** <how many fixed, shown wrong and deferred; the fixes a user notices most>
**Page:** <homes on `breakdown.md`, how many hold, and why each other one does not>
**Checks:** <what passed; each that failed; each not run or left to CI>
**Not reviewed:** <each file and fix no reviewer read, or "nothing">
**Only a person can check:** <how many checks, named by phase or AC; the report has the steps>
**Walk:** <the walk row, per `walk.md`>
**Full report:** <path of `<state>`, from the repo root when it is inside>

**Left in the code:**
- <a row each: every finding open, deferred, reported or ruled to stay, every AC not met, every effect on a user that stays, every case never seen on the real service; or "nothing">

<the asks, marked per `~/.claude/display.md`, one row each: what to decide → your recommendation; the reasons stand in the report; the last is the yes to Step 7: the commit, and every file cleanup deletes>
```

## Step 7: commit and guarded cleanup

- **User close:** Never commit or delete anything before the user approves, after the last message. When the branch is pushed, read CI status for the reviewed commit with `gh run list --branch <branch> --json headSha,status,conclusion` and report it. Never ask the user to wait, push, or open a PR. Write no evidence or tick of your own in the plan (plan-verifier's Manual Verification lines stay), run no `check-plan`, and never ask about an ADR or add its line to the plan. When the user keeps the plan folder: take the snapshot again and stop unless it still matches `reviewed_tree`, commit, skip the cleanup and `done`, and say that the folder stays, that the close is not recorded as done, and that `/adr` writes an ADR the plan asks for.
- **Autonomous lane:**
  1. Before publishing, confirm the commit's `git rev-parse <commit>^{tree}` equals `reviewed_tree`. Publish that commit if CI needs it under existing authority, with `python3 ~/.claude/scripts/tools/push_branch.py <repo> --no-pull`, the one push without a pull; when the remote refuses it, stop. Wait for green CI covering it. Stop without cleanup if CI fails.
  2. With credit recorded, take the snapshot again and stop unless it still matches `reviewed_tree`. Keep the ADR decision that `python3 ~/.claude/scripts/lib/close_state.py check-plan . --plan <plan>` prints; stop on refusal.
  3. With a plain Edit, tick each open Success Criteria box of the Close pass whose check passed, with one evidence line under it, and its `## Phase Status` line. Write nothing else in the plan.

In the same checkout, before drafting or deleting, run `python3 ~/.claude/scripts/lib/close_state.py prepare-cleanup . --reviewed-tree <reviewed_tree>` with `--plan <absolute plan file>` and `--task-dir <absolute task folder>` when Step 1 resolved them, or `--no-task` again when Step 1 used it and no task was added. After an autonomous tick, add `--after-tick --reviewed-adr <pre-tick yes|no>`. Stop on refusal. Use only the returned `task_dir`. Commit only reviewed changes and approved cleanup.

When it returns an `extra_files` name the last message did not list, stop, a lane too: print the message again with it, and for a user close get approval again. Pass `--extra-file <name>` for each listed file below. After an autonomous tick, first commit the ticked plan when git tracks it.

- `adr: yes`: run `/adr close <task_dir>` (omit the path only when `task_dir` is null). Give it the selected plan, reviewed branch base, ticket source and the listed extra files. Commit the checked ADR and any guarded deletion, and name the ADR in one line to the user.
- `adr: no`: with a returned folder run `python3 ~/.claude/skills/adr/scripts/adr_flow.py cleanup-close --task-dir <task_dir> [--extra-file <name>]...`, then commit the deletion if tracked. Without a folder, skip deletion.

Never delete by hand after a refusal. Run `python3 ~/.claude/scripts/lib/close_state.py done .`, with `--adr <committed ADR path>` for `adr: yes`. Report done only from its `action: done` and committed boundary.

**Branch diff in hunk.** After the final commit, cleanup included, once `git status` is clean, make one `hunk-notes --base <base>` call with the walk's stops at their committed lines. After a commit by hand, make it on your next turn that finds the tree clean. A failed call, as with no hunk session, never blocks the close.

## Arguments

$ARGUMENTS
