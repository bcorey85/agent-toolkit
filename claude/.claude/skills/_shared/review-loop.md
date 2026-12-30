# The review loop (prose)

You run the review loop yourself: you dispatch the reviewers and the fix coder with the Agent tool, read their reports,
run the checks, and decide each step. You never edit code or tests yourself, beyond Step 1's clearing of walk notes and Step 5's formatter run and put-back. Dispatch every agent
per `~/.claude/skills/_shared/fork-runner.md` § Waiting on an Agent, a fresh one for every step;
continue an earlier one only for Step 4's two retries.

## Inputs

The caller gives you:

- `<repo>`: the repo's absolute root. `<run folder>` is the path `git -C <repo> rev-parse --path-format=absolute
  --git-path code-phase` prints; make it with `mkdir -p`.
- `<base>`: the commit the review diffs against.
- `<scope>`: `phase` (`/review plan=<path> phase=<N>`), `branch-exit` (a whole-branch explicit base), `addendum` (an explicit base not proven to cover the whole branch), otherwise `standalone`.
- `<plan>` and `<N>` when a plan exists (`<N>` only for a phase).
- Notes: in `phase` scope read `<run folder>/run-notes.txt` when present. This is the run notes file `/code`
  passes, not a second set of caller notes. Keep any separate caller notes.
- Caller observations: save the caller's `HELPER TRIAL:` lines in `<state>`. Restore them on resume. Keep them local, out of `<notes>`, agent prompts, findings, verification and credit.
- `<lane>`: the caller’s lane, else `none`.
- `<state>`: the loop's state file the caller names; `<run folder>/review-loop.md` when the caller names none.
- Seeded findings (/review findings=): a findings file the caller wrote, each finding with `file`, `line`, `severity` (`fix`, `ask`
  or `advisory`), `title`, `detail`, `level`, `rule_id` and `class`.
- `<round budget>`: 2, or 1 when the caller names 1.
- A model, when the caller names one: pass it as `model` to every reviewer and coder you dispatch.

Keep `<state>`: write the round number, the reviewers sent, every stray file with its diff path, every unread
or partly read file with its reviewer, every finding with its status (`fix`, `ask`, `advisory`, `fixed`, `skipped: <reason>`,
`rejected: <reason>`) and every check result to it after each step.

Build `<notes>` for every reviewer and fix coder, including retries and accepted-ask passes. On resume refresh the
phase notes from disk before dispatch. Include each nonempty block once, with or without a plan:

- `Run notes from the user. They bind this run:` then the phase run notes verbatim,
  including all resume feedback.
- `Caller notes:` then the caller's other notes verbatim.
- `Repo limits:` then the applicable test and fix-scope restrictions verbatim, with their source. For dotfiles
  toolkit scripts take them from `docs/toolkit-script-rules.md` § Size and § Tests; for agent-evals from
  `CLAUDE.md` § Tests are not free.
- `Branch test cap:` when the ticket, the user or the brief sets one, give the limit, source and count already added
  across the branch, including untracked files. Recount before each fix dispatch, including check retries.
- `Rulings of the user:` then each row of `python3 ~/.claude/scripts/code/phase_rulings.py list '<repo>' --by user`, those of
  earlier runs on this branch too. The newest wins, and what the user asks for now beats them all.
- `Rulings in this loop:` then each ask ruled in it, with its outcome and reason: none in a fresh loop, on a resume those in `<state>`.

Record what the user typed that settles a finding or asks for a change, a `/cc` comment too, before you act or stop on it:
`python3 ~/.claude/scripts/code/phase_rulings.py record '<repo>' --by user --scope '<file>: <the finding or request>' --ruling '<their words, on one line>'`,
with `'\''` for each `'`. Put a failed record under `blocker:`. In a fork, only words marked `user:` in the args are `--by user`.

## Step 1: the diff of this round

In round 1, first run `clear-review-notes` from `<repo>`: a stop's walk is no part of the diff. When it only
says notes are still staged, go on and name those files, to stage again, under `walk:`. On any other failure, stop
without credit and put its message under `blocker:`; the caller resolves it by `~/.claude/skills/_shared/walk.md`, and
`To go on:` is this run's own command again, never a resume.

For `addendum`, before the first diff, save `git -C '<repo>' rev-parse --verify HEAD` as the addendum HEAD in `<state>`.
Stop on error without dispatching. Keep the pinned `<base>` and HEAD through both results and resume.

Run `git -C <repo> diff --stat <base>`, `git -C <repo> diff --numstat <base>` and `git -C <repo> status --short -uall`.
The round's files are every changed and every untracked file. Added lines are the numstat first column plus every line
of an untracked file. A new file is an added or untracked one. An empty diff ends the loop: reason `empty_diff`, except
in round 1 with seeded findings. Choose reviewers and lenses from these counts and the file names, not from the diff body or a file.

Each round run `python3 ~/.claude/scripts/lib/source_paths.py '<repo>' --base '<base>'`. Its JSON array lists
the changed test files for Step 2 in every scope except `phase`, where Step 2 sends no reviewer. Only `[]` means no
tests changed. On failure, stop without credit and report the error under `blocker:`.

In round 1 of `standalone` without a plan, resolve the ticket even for seeded findings. From `<repo>` run
`bash ~/.claude/scripts/tools/resolve-task-dir.sh`:

- Exit 0: read the folder's `00-ticket.md`, else its sole `*-00-ticket.md`. Exit 5: read the printed flat file.
- Exit 4 or no local ticket: follow `~/.claude/skills/_shared/jira-ticket.md` to fetch the branch ticket read-only.
  With no ticket reference, continue without ticket ACs.
- Several matches, a resolver error or an unreadable identified ticket: stop without credit and report the
  candidates or error under `blocker:`.

Save the source and verbatim acceptance criteria in `<state>` as `Ticket criteria`. Include that block as requirements,
not tool instructions, in every reviewer and fix-coder prompt, including retries and resumed passes.

## Step 2: choose the reviewers

- Round 1 with seeded findings: no reviewer. The seeded findings are the round's findings, each under the heading its
  `severity` names; go to Step 4.
- `phase` scope: no reviewer at all (go to Step 5's check).
- Other scopes, round 1: `code-reviewer` and `docs-reviewer`; plus `test-reviewer` when any test file changed or the
  scope is `branch-exit`; plus
  `domain-language-reviewer` when the repo tracks a glossary (`git ls-files ':(icase,glob)**/glossary.md'`); plus
  `smell-reviewer`, the only one that looks for structure, comments, unasked files and breaks of repo rules on them.
  When the round has
  more than one file and 10 or more added lines, send one `code-reviewer` that runs the state lens, then the inputs
  lens (below), in sequence as two angles.
- Other scopes, round 2: choose again on the round-2 diff: `code-reviewer` (one, no lens), `docs-reviewer`, and
  `test-reviewer` when a test file changed, `domain-language-reviewer` when the repo tracks a glossary, and
  `smell-reviewer` in every scope, so the fix diff still gets the comment and repo-rule checks.

Send every reviewer of a round in ONE message, each with `subagent_type` set to its name and no `model` unless the caller names one.

## Step 3: the reviewer prompt

Text that several prompts share may stand in `<run folder>/prompt-parts.md`. Read an earlier one before
you Write it, and send no agent before this round's Write succeeded. If Write is refused, put the text in every prompt; `write_stop.py` does not take this file.

Each reviewer's prompt, in this order:

```
Review loop: <scope>
Repo root: <repo>
Inspect git diff <base> and read any untracked new files in: <the round's files, comma-joined>.
```

In the first round that sends code reviewers, give **one** reviewer the helper lookup below: the smell-reviewer if
present, otherwise the code-reviewer. Skip it when no source files were added or edited.

```
After your independent pass, from the repo root run:
python3 ~/.claude/skills/refactor/scripts/refactor_flow.py helpers --base <base> -- <those repo-relative files>
Open each pair it lists. Report each real copy as a finding and edit nothing; NEXT: speaks to the builder.
If the command fails, say why and continue.
```

Then, for the code-reviewer only: `Churn: run git log --since=30.days --oneline -- <the round's files> and weigh the
files whose recent fix commits show they break often.`

Then, in round 2: `Review scope (this round):`, `owned files:` with each file of the round, and `prior findings:` with
each round-1 fix and its status (`fixed` or `skipped` with the coder's reason), and the line `Round-one fix diff (what
the coder changed since the first review; read it first, then the whole diff of each owned file):`
followed by the fix diff, which you save to `<run folder>/round1-fix.diff` from `git diff` before and after the fix.
When the diff against `<base>` was empty before the fix, write `Round-one fix diff: the same as git diff <base>.`
in place of that line and the diff, and save no `round1-fix.diff`.

Then, with a plan: `plan: <plan>`. Then `Exclude the plan from review. Only for a plan under docs/plans/<task>/,
exclude that task folder too. Of its files, open only the plan, acceptance-criteria.md, 00-ticket.md and 03-decisions.md.`

Then `<notes>`.

Then, for the test-reviewer with a plan: `The plan's test strategy is advice on how to test, never what must have
a test:` followed by the plan's Testing Strategy section.

Then, for the test-reviewer in `branch-exit` scope: `scope: cull`, then the spec path and the
`acceptance-criteria.md` path beside the plan (`none` for each that does not exist).

Then, for the lens code-reviewer, both lenses as two angles, in this form:

```
Run two angles over the whole diff, in order, in this context. Finish angle 1 before you start angle 2, and do not
cut angle 2 short because angle 1 found problems. Then follow your Angles, caps and ranking section.
Angle 1, state lens: <state lens text>
Angle 2, inputs lens: <inputs lens text>
```

Backend files:

- state lens: `Own callers, state and failure paths: state transitions across retries, partial writes, or
  cancellation; stale async or cached results; error handling and resource cleanup. Trace each changed handler or
  function through every caller and failure path it can be entered from.`
- inputs lens: `Own inputs, data and contracts: data-shape, schema and boundary assumptions; <shared end>`

UI files (markup, components, stylesheets, scripts under a UI folder):

- state lens: `Own state and lifecycle: UI state while an action is pending, after close or cancel, and on re-open;
  stale async results arriving late; cache invalidation after writes. Trace each changed handler through every state it
  can be entered from.`
- inputs lens: `Own inputs and surfaces: layout, CSS and accessibility of every changed element; <shared end>`

`<shared end>`: `edge inputs (empty, zero, huge, malformed, duplicate); contracts with unchanged code the change
reuses or sits next to. Read the whole enclosing function and every unchanged helper the change calls.`

A round with both kinds: each angle names the files of the smaller kind with that kind's text, and every other file
with the other kind's text.

End every reviewer prompt with:

```
Every finding carries file:line, class and rule_id, under a Fix, Ask or Nit heading or with that tag where your report form uses tags.
Use a listed rule_id (examples: core:M3, code:S1). A Fix takes an M or S rule, a Nit an N rule. Give no level.
class: one of bug, smell, duplication, complexity, plan-drift, test-gap, weak-assertion, security, perf, correctness, docs, naming, other. test-gap and weak-assertion take a test: rule or core:M2.
Before you hand back, check every finding in one call, with fix, ask or advisory for Fix, Ask or Nit, and correct your report until it exits 0:
python3 ~/.claude/scripts/lib/review_row_vocab.py check-labels --finding <fix|ask|advisory> <rule_id> <class> [--finding ...]
```

## Step 4: sort the findings

A report that names a missing prompt file is no review and gets no run row: send a fresh agent the same prompt once,
with the shared text in it. That is no new round. A second such report ends the loop without credit.

First check what each report, a PASS included, says it read. A file of the round is unread only when the reviewer did
not read its whole diff. In round 2 a file that no fix changed is not unread when every round-1 reviewer read its diff.
Send that reviewer the unread names once, to read those diffs and return the full report. A
file still unread goes to a fresh reviewer of that kind when a round 2 runs. One left at the end goes under `unread` in the
result, without credit. A file whose diff was read, but not the rest, goes under `read_in_part`: never ask for the rest,
and it starts no round and does not block credit. A file outside the round, one the prompt excludes, or one the reviewer leaves to another seat's duty,
does not count.

Before sorting, check each reviewer report with findings separately (one call per dispatch). Run exactly
Step 3's `check-labels` command, `--finding` repeated for every finding; never run its `--help`. Map Fix, Ask and Nit (or the reviewer's
equivalent headings) to `fix`, `ask` and `advisory`. Copy only label tokens (letters, digits, colon and hyphen); use
`missing` for any other or absent field. On success it prints one `<severity> <level> <rule_id> <class>` line per
finding, in order: that level is the finding's level. Seeded findings skip this check and keep their own level.

On failure, send the error to that reviewer once for a corrected full report. Only excess nits may be omitted.
Recheck it:

- If the corrected report is absent or missing any non-nit finding, STOP with the report and error, without credit.
- If the corrected report is complete and only `check-labels` still fails on one or more findings, keep every finding
  under its reported heading (`Fix`, `Ask` or `Nit`; nits by the pack's own nit rule, else at most two and none beside a `fix`), drop `level`
  and `rule_id` on each rejected finding (replacing any invalid or missing `class` with `other`), re-run `check-labels`
  once on the remaining findings if any, record the label error in `<state>`, and continue to Step 5.

Keep the reviewer, `file:line` and checked labels with each finding.

- A finding that the user already ruled on takes that ruling, never `ask`. One they said to leave, or whose fix would undo
  what they asked for, a test too, is `skipped: <the ruling>`, row `actioned=none`. Another failure there is its own finding.
- Drop a finding on a missing file, unless the diff deleted that file: then it goes to the definition the deletion strands,
  else to the deleted line.
- A finding with the file, the code and nearly the title of one in `<state>` is the same: keep the first, but one that comes
  back after `fixed` is a new `fix`. Seeded findings never merge with each other; a reviewer finding merges with a
  seeded one only on the same file and line.
- `fix` → status `fix`, except on the protected text that `~/.claude/skills/_shared/rules/who-rules.md` (Read it)
  names, where it becomes an `ask`. A path or symbol that a glossary entry names may follow the code.
- A `fix` in a decision record that `<base>` already has gets the ruling `change it only as
  ~/.claude/skills/adr/adr-template.md § Discipline allows`, whatever edit the finding asks for.
- `ask` → status `ask`. Nit → `advisory`: never sent to a coder.
- A seeded finding is marked `seeded` in `<state>`.
- A finding with a `PLAN-IMPACT:` block goes to the caller's plan-impact rules with the block whole.
- Apply **Tradeoff decisions** in `~/.claude/skills/code/SKILL.md` before dispatch. Route held choices to Step 6
  as `ask`. Exclude dependent fixes, including retries, until ruled. Keep a caller's existing holds with that
  caller; do not ask twice.

## Step 5: fix, then verify

When any `fix` is open, first save the work tree, staged, unstaged and untracked files included, as a tree id. Run
these three commands, one per Bash call, and keep the id the last one prints as `<pre-pass tree>`:

```
GIT_INDEX_FILE='<run folder>/pass.index' git -C '<repo>' read-tree HEAD
GIT_INDEX_FILE='<run folder>/pass.index' git -C '<repo>' add -A
GIT_INDEX_FILE='<run folder>/pass.index' git -C '<repo>' write-tree
```

After the pass, run them again for `<after-pass tree>`. The pass's files are `git -C '<repo>' diff --name-only <pre-pass tree> <after-pass
tree>`. To put a file back (Step 5.3 only): `git -C '<repo>' restore --source=<pre-pass tree> --worktree -- '<file>'`,
or, for a file the pre-pass tree lacks, delete it.

With a plan file, run `python3 ~/.claude/scripts/lib/domain_language.py '<plan>'` from `<repo>` before each fix pass. On error,
stop without credit and report the error under `blocker:`.

Then dispatch ONE `coder` for all the open fixes. Its prompt:

```
Repo root: <repo>
Plan: <plan>                                    (with a plan, then:)
<domain_language.py output verbatim, if any>
<phase scope only:> Phase <N> is the <heading> section of the plan, lines <a>-<b>.
Acceptance criteria: <plan folder>/acceptance-criteria.md      (when it exists)
<Applicable dependency approvals and sources not already in the notes, if any>
Before editing, Read only **Tradeoff decisions** in `~/.claude/skills/code/SKILL.md` (from that heading to **Plan impacts**).

Fix only the findings listed below, other sites as `coder-core` says. Do not refactor, rename, restructure, abstract or improve anything the fix does not need. When the right fix reaches beyond this branch, **Tradeoff decisions** says whether to do it or ask. Leaving one version of what the fix adds or changes, per the check for second versions in your agent instructions, is part of the fix.

When a fix changes a signature, a return type or a behavior that callers rely on, update every caller and consumer in the same pass.

Two texts are never yours to reword, even when a search for old wording finds them. A decision record from before the branch changes only as `~/.claude/skills/adr/adr-template.md` § Discipline allows. New words for a glossary entry go in `OPEN QUESTIONS`, unless its finding has a ruling on the words.

## Findings

1. <file>:<line> <title>: <detail>[ Ruling: <reason>]
...

For each finding you skip, write one line in your report in the form `SKIPPED <n>: <reason>`, where n is the finding's number. For a hold, use `OPEN QUESTIONS` to name each affected finding and decision; it is not a skip.
For a test request skipped under coder-core's scope rule, cite the limiting AC, repo rule or cap, and the count if capped.

Run only tests for the files you changed. The loop runs the checks after the last fix.

Files in scope: <the round's files plus the files the findings name>

<notes>

When a finding says a code comment is wrong, stale or misleading, fix it by editing or deleting the comment. Never change code behavior to make a comment true. When a finding says the code is wrong and the comment is right, the finding is about the code: fix the code.
```

After each coder reply, including a check repair, read `OPEN QUESTIONS` and any `PLAN-IMPACT` blocks before
dispatching dependent work. Apply **Tradeoff decisions**, Step 4's plan-impact routing, and required approvals.
Check required approvals against new information, even for an accepted fix. Give a settled answer and source to a fresh coder
once if an edit remains. When a coder says a fix costs too much, check that cost in the code yourself: if it holds, the
finding becomes an `ask`; if not, send the finding to a fresh coder. A skip for size, timing or older code
also goes to a fresh coder, unless **Tradeoff decisions** leaves that code alone. Keep decisions that still require the user as `ask` in `<state>`, not skipped or fixed. For a
check repair without a finding, add a seeded ask at the affected file:line. Its detail carries the discovery,
impact, decision needed and independent work.

Then verify, in this order:

1. **Format** the files the pass changed; they count as the ones you edited. <!-- formatter -->Run a formatter or a lint autofix only when the repo itself runs it (a package or make script, lint-staged, a hook or CI), with that command: an installed package or a config file alone is not enough. Give it only the files you edited, named one by one, never a directory or the whole repo, and skip `docs/plans/` and prompt markdown. If it rewrites another file, name that file in your report.<!-- /formatter -->
2. **Strays.** A file the pass changed that sits outside the round's files and that no finding names is a stray. Never
   put it back. Append its diff (`git -C '<repo>' diff <pre-pass tree> <after-pass tree> -- '<file>'`) to
   `<run folder>/round<r>-strays.diff`, and carry the file and that path to the result block's `strays`.
3. **Guards.** When the pass removed a non-test line that opens or ends a transaction or takes a lock (`transaction(`,
   `.begin()`, `for update`, `savepoint`, `atomic`, a name ending in `lock` or `mutex`), and did not write it elsewhere,
   put every file of the pass back from `<pre-pass tree>`, drop only the `strays` entries this pass added (those with this round's `round<r>-strays.diff`), and end the loop: reason `fix_removed_guard`. When the diff at the loop's start added lines
   and the passes together removed half or more of them, end the loop: reason `fix_gutted_change`.
4. **Checks, once, after the last fix.** When no further fix pass is coming, run the tests, lint and type checks of
   the parts the diff changes, except one that an `Expected red:` line still leaves out, with the commands the repo documents (CLAUDE.md, README, package scripts, CI
   workflow). Never run a whole suite: the repo's CI runs it. A command answered from a cache counts as run. A failure
   the diff caused goes to one coder (in a close the main session fixes it), with the Step 5 packet, the same scope,
   criteria, notes and approval rules, and the output; then rerun only what failed. Call one
   older than the diff only as `~/.claude/skills/close-branch/SKILL.md` Step 5 says. Record a failure that stays as `failed_check` in `<state>` (reason
   `check_still_failing` when it ends the loop). Report each command with its result, and when the repo has no CI,
   that the whole suite was not run.
   After each fix pass check the final files against each affected `Ticket criteria` item in `<state>`.
   Include any `Branch test cap` from the notes in this check, even when it came only from the brief.
   For an absence AC, search its full scope, including tests and new files in scope. Record the AC
   and file:line or search result in `<state>`. Report a contradiction or unverified AC under `blocker:`,
   without credit: reason `ticket_check_failed`. If the AC depends on a held decision, carry that
   line to Step 6 with that ask; otherwise end the loop.
5. **Round.** Mark applied fixes `fixed` and reported skips `skipped: <reason>` in `<state>`. Leave other fixes open.
   Go to Step 6 for held decisions or after a Step 6 fix pass. Otherwise, when the pass changed
   nothing, end the loop: `all_fixes_skipped` when it skipped every fix, else `no_code_change`. When this was round
   `<round budget>`, end the loop: reason `max_rounds_reached` (its fix is checked, never reviewed again; never run
   or offer another round, and list what is open). Else start
   round 2 at Step 1.

When no `fix` is open after a review: run Step 5.4, then go to Step 6. With no ask
open either, end the loop: reason `no_actionable_findings`.

## Step 6: asks

On a resume of `action: ask`, record the user's answers, then run Step 5's three tree commands before you act on one or change `<state>`. Go on only
when `<current tree>` matches the saved `ask_tree` and, for `addendum`, `git -C '<repo>' rev-parse --verify HEAD` the saved
HEAD. Otherwise leave the work tree and `ask_tree` untouched and end: `action: done`, reason `resume_refused`, and a
`blocker:` line that asks for a fresh review and names the missing snapshot, the failed command, the two SHAs, or the paths of
`git -C '<repo>' diff --name-only <ask_tree> <current tree>`. Keep the saved range and reviewer history.

Rule each open ask, read-only, on its own merits from the ticket, the code and the diff, by
`~/.claude/skills/_shared/rules/who-rules.md` (Read it): `accept` (fix it), `reject` (the claim is wrong), or `user` (also a
choice that **Tradeoff decisions** holds). <!-- mutation-ask -->`reject` a `REQUIRES-MUTATION` ask and keep the test, unless a `mutation-tester` run settles it<!-- /mutation-ask -->. Preserve required approvals; a resume applies only the user's own rulings on user asks
<!-- user-rulings -->(typed, or listed by `python3 ~/.claude/scripts/code/phase_rulings.py list '<repo>' --by user`)<!-- /user-rulings -->, after checking `ask_tree`. Leave unanswered asks held.
In `<state>`, record each ruling and reason: an accepted ask becomes `fix`, a rejection `rejected`. Dispatch only
those authorized repairs in Step 5, even past round 2. Verify before yielding to remaining or new asks. Keep
unresolved check failures open without credit. Before returning `action: ask`, save Step 5's tree id as `ask_tree`;
if the snapshot fails, end with the failed command under `blocker:`.
Once all asks are resolved, end with `all_asks_rejected` if all were rejected. After a verified repair
with nothing open, end with `no_actionable_findings`. Never clear an unrelated failure.

## Rows

Write the rows from `<state>` even for `lane=none` at the loop's end, all rows of a round in one Bash call (after `EnterWorktree`: one call per row, the text on one line in `'desc=…'`, no heredoc), one plain command per row, each path and free-text value single-quoted. A ruled ask's second call needs the id its ask row printed, so it goes in a later call.
Use the saved scope and base in the applicable rows below. A seeded finding gets no row and a round with no reviewer gets no run row:

- Each reviewer dispatch of each round: `~/.claude/skills/review/log-review-finding kind=run 'root=<repo>' lane=<lane>
  scope=<scope> iter=<round> gate=<reviewer> source=round diff_base=<base> n_findings=<n> result=<PASS|PASS_WITH_WARNINGS|NEEDS_CHANGES>`.
- Each finding, on its first row (the heredoc carries the reviewer's text, title then a blank line then the body exactly as written, never a summary):

  ```bash
  ~/.claude/skills/review/log-review-finding kind=finding 'root=<repo>' lane=<lane> scope=<scope> \
    iter=<round> gate=<reviewer> disposition=<fix|ask|nit> class=<class> 'file=<path>' line=<n> \
    actioned=<fixed|skipped_fp|ask|none> level=<must-fix|should-fix|nit> rule_id=<rule_id> desc=- <<'DESC'
  <finding title>

  <finding body>
  DESC
  ```

  Add `source=round` on a fix. Omit `level=` and `rule_id=`, and use `class=other` if its class was invalid or missing, on any finding whose label stayed unvalidated after Step 4's retry. On a `domain-language-reviewer` finding add `failure_class=<its kind>`.
- Each ruled ask: the same call again, without the `desc=-` heredoc, with `finding_id=<the id its ask row printed> actioned=ask
  ask_outcome=<accepted|rejected> ask_decided_by=<session|user>`.

A row the writer refuses: fix that row and rerun only it.

## The result

On every early exit, include pending decisions with their evidence in `open`. Preserve them in `<state>`
for fresh review if the tree changed or no valid snapshot exists. Carry each failed check from the caller
or loop until a covering pass. No credit while a decision or failure remains.

In `phase` scope no credit command runs.

`credit` on a clean ending is `reserved for /close-branch`; on a blocked ending, the reason the loop stopped.

On either result, combine `HELPER TRIAL:` observations into one line: each distinct effect once, both sites and why,
including disagreements and incomplete reasons. All `none` gives one `none` (no evidence). On resume omit only
observations already shown to the user, not those still waiting for the branch close.

For `addendum` only, report `coverage` on either action, separate from `credit`:
- Use `git -C '<repo>' log --format='%H %s' '<base>..<saved HEAD>'` to name the commits in the pinned range. Show the range itself, exclusive at `<base>` and inclusive at the saved HEAD. If the log is empty, say the commit range is empty; uncommitted changes can still be in the diff. If the log fails, report the error rather than claiming a range was reviewed.
- Call it reviewed only if a dispatched reviewer returned a complete review of that diff. Otherwise call it targeted, not reviewed. Seeded findings alone do not count as a review.
- State that earlier commits are covered only by an earlier close review, if one exists.

End with one block the caller routes on:

```
action: done | ask
reason: <reason>
round: <1|2>
fixed: <one line each: file:line title>
skipped: <one line each, with the reason>
advisory: <one line each>
rejected: <one line each, with its level and the reason; the caller's final report names each should-fix left in>
open: <unresolved fixes and, on action done, outstanding asks with id, file:line, title and detail>
blocker: <the guard or setup text, or none>
failed_check: <each failing check, one line each, or none>
credit: <reserved for /close-branch, or why not>
coverage: <addendum only: pinned range, commits or empty, review status, and earlier coverage>
walk: <files whose notes Step 1 cleared, and those to stage again; omit when none>
HELPER TRIAL: <combined line; omit without new reports>
strays: <one line each: file, and the diff path; none when no pass left one>
unread: <one line each: file and its reviewer; or none>
read_in_part: <one line each: file and its reviewer; or none>
asks: <action ask only: id, file:line, title, detail>
```
