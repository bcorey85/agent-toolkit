---
name: close-branch
description: The one closing phase. Scripts first, then two report-only reviewers in parallel (structure, test intent), one coder that fixes their blocking findings only (non-blocking items defer to one follow-up item), then the review loop over the whole branch (review rounds and fix passes, full check, review credit, and plan-verifier verdicts), then the recap sheet. Use for "close the branch", "/close-branch", and the plan's Close pass. Hands back a read queue, then prompts to commit, push, open the PR, run /adr, and delete the plan folder once the user has read the diff.
allowed-tools: [Bash, Read, Write, Glob, Grep, Agent, AskUserQuestion, Skill]
---

# Close branch

One pass over the finished branch: two reviewers read the same tree at once, one coder fixes their blocking findings, and the review loop reviews the whole branch, runs the full check, credits the tree and has plan-verifier check the criteria. Reviewers never edit.

## Step 1: scripts first

`<run folder>` is `git rev-parse --path-format=absolute --git-path code-phase` (create with `mkdir -p` before writing).

When `$ARGUMENTS` starts with `resume`: if Step 4 stopped on `action: ask` (`<run folder>/close-review-loop.md` holds pending asks), skip Steps 1–3 and resume Step 4 directly with the rulings; if Step 3 held on a decision, skip Steps 1–2 and resume Step 3 directly.

When the task dir has a `00-ticket.md`, first refetch the ticket per `~/.claude/skills/_shared/jira-ticket.md` and rewrite that file's `## Comments` section from it. When the task dir holds `prior-work.md`, run `/escape prod`.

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

For a ticket-only run with no task dir: GitHub issues go to `python3 ~/.claude/scripts/tools/queue_ticket.py <issue>...`, each issue as its url or `owner/name#n`; any other ticket is fetched per `~/.claude/skills/_shared/jira-ticket.md` into `00-ticket.md` in the folder `bash ~/.claude/scripts/tools/resolve-task-dir.sh --branch-home` prints. That folder is the task dir and the loop's `<criteria>`. When `queue_ticket.py` says the issues hold no criteria, do the step it names before Step 2.

## Step 2: two reviewers in parallel

Send both `Agent` calls in ONE message. Omit `model` on each. Each reports and does not edit.

1. `smell-reviewer` — the finder prompt `branch-prep` printed, verbatim. Every finding carries `file:line`, and duplication names the sibling's `file:line`. A cast or `?? default` papering a fixable wide type is a finding.
2. `test-intent-reviewer` — `scope: cull`, the branch diff (`git diff <base>` plus the untracked files), the spec path, and the `acceptance-criteria.md` path beside the plan.

While they run, read the diff yourself for a surprise neither is placed to see (a behavior change, a dropped case, a cross-file break) and note each as a finding.

## Step 3: one fix coder (blocking items only)

Merge the two reports, the hygiene and concentration findings and your own findings into one list, deduplicated by file and line. Each item keeps its file, line, source and proposed change. Split it into **blocking** (for the coder) and **non-blocking** (deferred to one follow-up item):

- **Blocking (goes to the coder):** items that grade must-fix by `~/.claude/skills/_shared/severity-core.md` (a reviewer's `[blocker]`, or your own finding by the same ladder), plus confirmed duplicate implementations of the same behavior that can be consolidated without changing a public contract or resolving a design ask (cite both sites and reuse one implementation, even when the copies agree). Any test an item asks for must meet the impact bar in `~/.claude/skills/_shared/severity-core.md` with no existing test catching it; never a private helper or verbatim wording/markdown test.
- **Non-blocking (deferred, not dispatched to the coder):** every remaining should-fix and nit item, out-of-bar test requests, feature creep, `OVERSIZED`/`TEST-FANOUT` cleanups, and `REQUIRES-MUTATION` culls. Group them into one follow-up item under `Open items` in Step 6.

Before dispatch and on each reply, apply **Tradeoff decisions** in `~/.claude/skills/code/SKILL.md` to the findings, `OPEN QUESTIONS` and plan impacts. Reserve ticket AC changes and required approvals for the user. Take other authorized blocking proposals; defer non-blocking asks.

Give each coder the Step 5 tradeoff instruction and, with a plan, its terms per `~/.claude/skills/_shared/review-loop.md`. On error stop before dispatch.

Dispatch `coder` once for authorized blocking fixes, skipping an empty list. Split into two sequential dispatches only above **12 items** or **8 files**. Each coder tests its changed files. Exclude work dependent on a pending decision from both dispatches.

If decisions remain, stop before Step 4 with each open finding, completed work and failing checks. On resume recheck the current diff; dispatch only authorized outstanding work. Leave unanswered findings open. Pass outstanding check failures, including those from before a ruling, to Step 4 as caller notes.

## Step 4: the review loop over the whole branch

`<repo>` is the repo root, and `<criteria>` is the ticket, task dir or plan from Step 1 or `## Arguments`. Make no repo edit until the loop ends.

- **Outside a `code-fork`:** never delegate to a general-purpose agent. Write any caller notes (such as unresolved Step 3 check failures) to `<run folder>/close-review-notes.txt`, then invoke the Skill tool with skill `review-run` and one `key=value` per line: `repo=<repo>`, `base=<base>`, `scope=branch-exit`, `close_check=true`, `lane=verify`, `state=<run folder>/close-review-loop.md`, and when set `plan=<plan>`, `criteria=<criteria>`, `ci_gate=<run>`, `notes=<run folder>/close-review-notes.txt`, plus any `HELPER TRIAL:` lines from the finder and coders (caller observations, never notes).
- **Inside a `code-fork` (a `/code` Close pass):** run `~/.claude/skills/_shared/review-loop.md` inline with those same inputs.

Read the loop's result block and act:

- `action: ask`: stop before Step 5, put the asks, blockers and failed checks to the user, and outside a `code-fork` end with `To go on: /close-branch resume <your ruling>`. On resume, outside a `code-fork` invoke the Skill tool with skill `review-run` and args `resume state=<run folder>/close-review-loop.md <rulings>`; inside a `code-fork` go inline to `~/.claude/skills/_shared/review-loop.md` Step 6 with the rulings. Leave the saved state untouched until Step 6 checks the tree. With a plan, record the rulings in `03-decisions.md` or `## Plan Deviations` after resuming that tree.
- A blocker, a failing check or an open finding: an open item; put its text under Open items.
- `credit` other than `recorded`: an open item; put its text under Open items.
- `strays` other than `none`: list each line in the recap.
- `criteria` of `NA`: not a pass; surface it to the user.
- `criteria` deferred rows: list each row in the recap.
- `criteria` gaps: list them. Offer `/review findings=` (or `/code` for net-new work) and rerun `/close-branch` after.

## Step 5: log the smell review

Log the smell-reviewer's run per `~/.claude/skills/_shared/refactor-rows.md`: the run row `branch-prep` printed and one finding row per smell-reviewer finding. Then go on to Step 6.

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
rg -n -i 'sign-?off' <the plan's folder>/03-decisions.md <the spec path>
```

Run the deferred queue read:

```bash
~/.claude/scripts/tools/deferred_findings.py
```

Companion branches: for each other repo the spec's phases or handover list name, run `gh pr list --repo <owner/name> --head <branch> --state all` on the branch the plan names. Tell a pushed branch from a never-pushed one with `git ls-remote --heads <remote-url> <branch>` (empty output: not pushed). A pushed branch with no PR goes first under **Companion branches** as `<repo>@<branch> — no PR`, and the recap's `Next:` line starts with opening that PR. A branch that is not pushed is listed as `<repo>@<branch> — not pushed`, and `Next:` never says to open a PR for it; it says to push it. No other repo named → `none` under **Companion branches**.

Write the recap below to `<run folder>/close-recap.md` (`git rev-parse --path-format=absolute --git-path code-phase`) with the Write tool, then print it. Assemble it from what you already hold; never dispatch an agent for it and never re-read code for it:

```
## Branch recap — <repo> @ <branch>

<Lead with the result in ordinary use or the practical limit that matters most. Trace the main behavior path and link the code or doc to read first.>

<From the existing surprise read and review evidence, surface any material mismatch with a reasonable expectation, even if intentional. Give the trigger, who is affected, the consequence, any workaround and file:line evidence. Distinguish verified outcomes from open questions and intended trade-offs from defects. Omit if none.>

<Report material changes to test expectations and why, separately from review or verification gaps. Omit if none.>

### Change map                    (from git diff --stat)
### Close pass                    (findings by reviewer: fixed / shown wrong / deferred / ask; the loop's rounds, check, credit and criteria result; deferred close-pass rows)
### Helper search                 (the loop’s combined HELPER TRIAL: line, if any; not findings)
### Criteria changes              (each sign-off line rg printed: the AC, what changed, who signed, when)
### Concentration                 (paste concentration.py's Concentration gate: and Diff split: lines verbatim, including any TRIGGERED or OVERSIZED: verdict)
### Deferred findings             (deferred_findings.py's line as printed, or each row triaged fixed / stale / carried)
### Companion branches            (<repo>@<branch> — <PR url, or "no PR", or "not pushed">; or "none")
### Smoke-test checklist          (concrete verification steps from the loop's criteria checklist and every human-only item — no empty section or <model> placeholders)
### Open items                    (asks, one consolidated follow-up item for deferred non-blocking findings)
### Still unstaged                (from stage.mjs, blast-radius order)

Next: read the residue and run the smoke checklist, then reply to commit, push, open the PR (when none exists), run `/adr <plan folder>`, and delete the plan folder.
```

Build Criteria changes from the `rg` output only. A sign-off that another session wrote, not the user, is listed as `not the user's sign-off: the AC stands`. Write `none` only when `rg` printed no line. Any report that says whether an AC was cut or narrowed, the hand-back included, repeats this section.

## Step 7: commit, PR, and plan-folder cleanup

- **Interactive session:** after printing the Step 6 recap, prompt the user once they have read the diff and smoke checklist to go ahead with committing, pushing, opening the PR (when none exists), and running `/adr <plan folder>`. Do not commit, push, open a PR, or delete the plan folder before the user approves. When they approve:
  1. Stage the remaining changes, commit, and push (`python3 ~/.claude/scripts/tools/git_preflight.py` and `python3 ~/.claude/scripts/tools/push_branch.py`).
  2. Open the PR (`gh pr create`) if the branch does not already have one.
  3. When a plan folder exists, run `/adr <plan folder>` (writes the ADR and deletes the plan folder via `adr_flow.py finish`, or deletes the plan folder via `adr_flow.py finish --no-adr` when there is no decision), then commit and push that cleanup.
- **Autonomous lane** (orchestrating-session go-ahead, PR already open): commit and push the branch, then run step 3 directly without waiting for the user.

## What NOT to do

- Never edit code or tests yourself; the Step 3 coder does.
- Never `git commit`, push, open a PR, or delete the plan folder before the user approves after reading the recap (except an autonomous lane with go-ahead).
- Never trust `Phase Status` checkboxes.

## Arguments

$ARGUMENTS
