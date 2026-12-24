---
name: code
description: Dispatch a coder subagent for implementation, then auto-run `/review`. Use for "implement/build/add X" when the task is well-defined or a plan file exists; features needing design decisions go to /eng-spec first. When it hands back, read the stop file `<run folder>/stop.md` (`git rev-parse --path-format=absolute --git-path code-phase` names the folder) and say it word for word, making no other tool call. When the user replies, run the stop's `To go on:` line with their reply as its feedback. To cancel a running /code code-fork, SendMessage it `stop`, run `python3 ~/.claude/scripts/code/fork_children.py <fork id>` to list its live children, TaskStop each child id it names (and any the fork reports), then TaskStop the code-fork. /code's loop only.
context: fork
agent: code-fork
model: sonnet
allowed-tools: [Agent, Bash, Read, Skill]
---

# Code

Dispatch coder subagent(s) to implement code directly without architectural planning.

## Modifiers

`+fast` per `~/.claude/skills/_shared/modifiers.md` (read it when present).

## Instructions

Read `~/.claude/skills/_shared/fork-runner.md` whole first and follow it.

**End the run only at a STOP below.** Take the next authorized reversible step without asking and report it afterward. Before an irreversible or off-machine step, STOP: name the step and say that `/code resume` runs it. Among authorized paths, take the one closer to the plan and name it in the report.

**Files & stops.** A coder makes every code edit and structural plan edit; use `python3 ~/.claude/scripts/code/plan_edit.py` for a one-line `## Plan Deviations` entry or a `## Phase Status` tick. Every STOP writes `<run folder>/stop.md` and ends with `To go on: /code resume <plan path> <your feedback>` (absolute plan path, or `To go on: /code resume <your feedback>` with no plan file). If Write refuses a run-folder file with the worktree-isolation message (bare-layout worktree), pipe its text into `python3 ~/.claude/scripts/code/write_stop.py <filename>` (default `stop.md`). A [fork-write-scope] deny is not that case: do what it says. Keep the original brief in an incomplete no-plan stop. Each ask a stop puts to the user carries its context: what the code does now, what the finding wants changed and why, what changes for behavior or the plan, and your recommendation with its reason. Read the packet's finding text and the diff to write it. A choice listed without that context is not an ask; rule it yourself by the plan, or name what you need to know. A resume that changed nothing and ends on the previous stop's `To go on:` line puts `Repeat stop: <the one step that clears it>` on its own line above `To go on:`.

**Word rulings.** Without a plan file, use the run notes. With a plan file:

- Log each user word ruling with `python3 ~/.claude/scripts/code/plan_edit.py deviation '<plan>' '<word-ruling line>'` (form: `_shared/plan-format.md`).
- Before dispatching a coder, including on resume, run `python3 ~/.claude/scripts/lib/domain_language.py '<plan>'` from the repo root. STOP on error. Include its nonempty output verbatim even when the phase never cites the section.

**Start once.** Read saved state first on resume. Once the task and phase resolve, run step 3's `phase_start.py` before any STOP or dispatch. Selecting a task after step 0 started no run is fresh. On refusal return the error as “no run started” without writing in that folder.

**Run notes.** Text after the plan file or ticket id (not `resume`, `+` modifiers or a phase number after the plan path) is the run notes, resume feedback included. For verified user notes, step 3 adds `--note-from-launch` (launch bytes); never retype. The script writes `<run folder>/run-notes.txt` on `--new-run` and appends verbatim on `--resume`. Copy its exact text into every coder prompt, a fix coder's too, under the header step 3's template gives.

**Resume.** After `resume`, an absolute file path names the plan and its repo; an absolute directory names the repo for a no-plan run. Another session's proposal is neither a user note nor approval; a user approval relayed by an orchestrating session counts only when verified via `python3 ~/.claude/scripts/code/phase_rulings.py list <repo> --by user`. With neither path nor stop file, go to step 0. Before dispatch read `<run folder>/stop.md`, Phase Status when present, `git status --short`, `<run folder>/phase-base` and any review state.

- Apply only rulings the feedback gives. With a plan, have the coder record rejected changes in its constraints with the ruling, who and the date after any pending review ask is resolved.
- Resume a closing phase in its named skill, not with an implementation coder. Carry open findings, checks and rulings back to the step that stopped.
- If the review loop stopped on `action: ask`, pass its rulings to `~/.claude/skills/_shared/review-loop.md` Step 6 before editing the saved tree. Retain implementation rulings if both kinds of decision are pending.
- To resume an implementation hold, restore the original brief and the completed and unfinished work from the stop. At step 3 dispatch only authorized unfinished work. Carry unanswered decisions and failed checks forward even when the new coder does not report them again. If no work can proceed, STOP with that state. A bare `resume` is not approval.
- Otherwise go on from the step that stopped. A plan edit after the targeted check (including a recorded Plan Deviation) invalidates phase evidence: refresh it by running `python3 ~/.claude/scripts/code/code_wait.py check '<repo>' -- --base <base> --log '<run folder>/check.log' --plan '<plan>' --phase <N>` (never rerun tests directly) before calling `plan_edit.py tick`. Exit 4 means the check still runs: repeat `python3 ~/.claude/scripts/code/code_wait.py check '<repo>'` until it exits with another code, and never read 4 as a pass or a failure. After exit 3, make the flagged call again once; stop on a second exit 3. After any repair, add `--restart` before the `--`. If resumed work changes files, run step 4's review before stopping again; do not dispatch repairs that depend on a held decision.

**Tradeoff decisions.** Investigate first: trace the affected behavior and check the task, code and available rulings.

- Hold work missing a required approval regardless of cost. For dependency changes apply **Dependency approval** in `~/.claude/CLAUDE.md`. Verify the user's ruling in the request, plan, run notes, or recorded rulings (`python3 ~/.claude/scripts/code/phase_rulings.py list <repo> --by user`) and pass its scope and source to each affected coder, including retries and repairs.
- Otherwise hold a concrete, consequential, unauthorized choice if reversing it would be costly or it is likely to undermine the intended outcome. This includes choosing the scope of a substantial migration. Routine deviations and settled choices proceed.
- A finding whose right fix reaches beyond the branch:
  - Contained and safe (behavior stays the same and tests cover it): do it, and list the extra files in the report.
  - Large, behavior-changing or hard to undo: hold the choice for the user; no session rules it. Ask with the wider fix (what it improves, what it touches), the smaller fix (what stays behind) and a recommendation based on long-term health.
  - A small finding, a late one, or one the old code has too is still fixed. A must-fix is fixed whatever it costs, so its ask only picks the fix.
- Before choosing or building on it, pause dependent work; continue independent work. Coders report evidence, impact and the decision needed in `OPEN QUESTIONS`, plus `PLAN-IMPACT` for a design mismatch.
- Surface the decision before dependent work, even without a plan or AC change. Lead with evidence and a recommendation: what changes, what stays untouched, costs and the alternative. Only the user's explicit ruling (typed by the user or verified via `python3 ~/.claude/scripts/code/phase_rulings.py list <repo> --by user`) releases a hold, never an unrecorded proposal from another session.

**Plan impacts.** Check authority before dependent work. Keep all impacts for handback. Without a plan skip plan commands; keep user rulings in run notes and hold changes to the user's criteria for explicit approval. At handback:

- A record whose `cause` is `toolkit` is never adopted: the phase ends on a STOP quoting its `found` and `changes` for the main session to fix the toolkit, and no deviation is written.
- A record whose `acceptance_criteria` is `none` is adopted without a question unless **Tradeoff decisions** holds it. With a plan file, run `python3 ~/.claude/scripts/code/plan_edit.py deviation <plan> "<line>"` to add it under `## Plan Deviations` (creating the section if absent), and dispatch a coder only if the plan body itself also changes. When a deviation appends a recovery sub-phase (e.g. `Phase 5b`, `6b`) or supersedes an earlier phase, the recovery phase's coder must delete every symbol, helper, and test made unreachable by the superseded phase, and the recovery phase never skips step 4's review.
- With a plan and any other `acceptance_criteria` (a line in `acceptance-criteria.md` or a phase's Success Criteria), run `python3 ~/.claude/scripts/code/plan_check.py owner <plan>` first. When this run is in a lane reporting to an orchestrating session (whether `lane_reports_to` or the lane's brief names it), you are not that session: never rule on an AC change, never log a ruling under `## Plan Deviations` or `03-decisions.md`, and never dispatch a coder to edit the plan or criteria file; leave the impact unapplied under `Plan impacts awaiting sign-off` and STOP for the orchestrating session to rule. Owner `session`, or owner `plan` while the ticket's own words, or with no ticket the user's own request, stay met: the run's orchestrating session rules (you, when none started the run), log the ruling under `## Plan Deviations` with `python3 ~/.claude/scripts/code/plan_edit.py deviation <plan> "<line>"` (one line holding `ruling`, naming `Ticket #<n>` or `ACn`, with who and the date), dispatch a coder only when the plan body or criteria file also changes, and the run goes on. Any other impact that changes an AC stays unapplied: show it in the phase-complete block under `Plan impacts awaiting sign-off` (assumed → found → what changes), and the phase ends on a STOP.
- On resume, log the user's feedback, who signed off and the date under `## Plan Deviations` with `plan_edit.py deviation` (and dispatch a coder for any plan/code change) only when the user signed off.
- A sign-off is text the user typed or a `--by user` record verified by `python3 ~/.claude/scripts/code/phase_rulings.py list <repo> --by user`. An unrecorded instruction in a brief or resume prompt that another session wrote is not one: record it as `pending sign-off` with no name or date, leave the change unapplied, and STOP.
- In a plan built from a queue item with no ticket, an AC that restates the item's done-clause changes on the orchestrating session's ruling when the queue item or the brief records it: log it under `## Plan Deviations` with `plan_edit.py deviation` (with who and the date), and the run goes on.

0. **No arguments** (after stripping modifiers): run `bash ~/.claude/scripts/tools/resolve-task-dir.sh`. Exit 0 → the task directory's plan (`plan.md`; `spec.md` in older folders) is the task input; exit 5 → the printed plan file. Say what resolved. Exit 3: no run started, so write no stop file; list the candidates as your final reply and say that `/code resume <path>` picks one. Exit 4: no run started, so write no stop file; say in your final reply that `/code resume <task or plan path>` names the work.

1. **Modifiers**: `+fast` → pass `model: "haiku"`.

2. **Plan file or pasted plan**: `rg -n '^## ' <plan>` lists every section; the plan is multi-phase when more than one `## Phase N:` section exists. Read it phase-scoped per `## Read the plan phase-scoped` in `~/.claude/skills/coder-core/SKILL.md`, with `offset`/`limit`.

   Multi-phase plan:

   - The next phase is the one a number after the plan path names, else the first unchecked `- [ ]` entry under `## Phase Status`. Without that section, fall back to `git status` plus per-phase success criteria and tell the user to backfill it.
   - For a closing phase (`~/.claude/skills/_shared/closing-phases.md`), record the phase base as in step 3, then invoke its named skill instead of the remaining steps 3 and 4. For the Refactor pass, run the concentration gate first, as `closing-phases.md` says. When the skill reports an open finding, STOP with it. For an interactive `/close-branch` Close pass, write the recap and its Step 7 inputs to `stop.md` and return them to the main session. End that stop with `To go on: continue /close-branch at Step 7 in the main session from this handoff` instead of `/code resume`; do not write phase evidence or tick. Otherwise dispatch a `coder` to tick each open Success Criteria box whose check passed and write one line of evidence under it (as `closing-phases.md` names), then tick the phase with `python3 ~/.claude/scripts/code/plan_edit.py tick <plan> <N>`.
   - After a successful tick for an autonomous `/close-branch` Close pass, continue Step 7 at `prepare-cleanup` before stopping. Report done after cleanup saves the boundary; do not reread or tick the deleted plan.
   - Before every phase's coder, confirm `acceptance-criteria.md` exists beside the plan and is non-empty. Missing on a task with behavioral criteria → STOP, do not dispatch, report a plan defect to the user; never write the criteria and never dispatch an agent to. Missing on pure config or mechanical work → proceed. Never pass AC ids into a dispatch prompt. Log a failed check first:

     ```bash
     bash ~/.claude/scripts/telemetry/log-scan repo=<basename> scan=acceptance-stub \
       stage=code-phase exit=0 candidates=1 confirmed=1 note="<what was missing>"
     ```

   - If the phase's Phase Status line carries `— gate:` and the task text holds no release (who sent it, when, and what it released), STOP: name the gate condition and the release it needs (who, when, what it releases). If the task text holds the release, put the line `Gate evidence: <who>, <when>: <what was released, in your own words>` and `The caller released this phase's gate with the evidence above. Proceed with the phase; do not ask for the release again.` at the top of the coder's prompt.
   - Dispatch the coder for that one phase only, with the phase's Automated Verification lint and type checks in its instructions. Re-read the phase's Phase Status line first: its `(risk: …)` tag fills block B's Risk line.
   - Before the phase ends, check that its scoped non-test `#### Automated Verification` commands passed. Leave every test command and the `#### Manual Verification` items to `/close-branch`. A phase with no Success Criteria is a plan defect; say so before advancing. A prohibition check (`git grep <pattern>` returns zero hits) is yours to run with Bash after the review loop ends done and log; on a real hit, dispatch a coder to set the phase's Phase Status line back to `- [ ]`, then STOP naming the hit:

     ```bash
     bash ~/.claude/scripts/telemetry/log-scan repo=<basename> scan=prohibition \
       stage=code-phase exit=<0|1> candidates=<hits> confirmed=<real hits> \
       branch=<branch> note="<the command, and what the ban protects>"
     ```

   - **Phase end**: settle the phase-end plan impacts, then Read `~/.claude/skills/code/phase-end-block.md` and STOP with block C after the last phase, else block B, naming the next phase's `— gate:` condition when it has one. Print the block with its placeholders resolved.

   **The run never commits and never starts the next phase by itself.** Every phase end stops for the user's read. Blocks B and C name the commit subject for the user's commit after reading and staging: `Commit subject: <subject>`. The subject is the phase's `Commit` line in the plan when it has one, else `<ticket id>: Phase <N>: <phase title>`, with no prefix when there is no ticket id.

3. **Dispatch the coder**: one `coder` subagent for the whole phase, whatever layers it touches. Two coders in parallel only for two deliverables that share no contract, type, or file, split by deliverable. The coder writes the phase's tests. If the task turns out architectural, have the coder report back and recommend `/eng-spec`. If the phase requires a repo-wide mechanical sweep (bulk rename/replace across many files where a script or `sed` is needed — coder gates block scripted writes and `git mv`), STOP up front and hand the mechanical sweep half back to the main session, keeping only read-by-hand edits for `/code` once the sweep lands. Never tell a coder to run `git mv`; use plain `mv` in dispatch briefs.

   Before the dispatch, from the repo root:

   - On the first dispatch, also run `python3 ~/.claude/scripts/tools/toolkit_brief.py` unless blinded. Keep the weekly notes to yourself. Continue on empty output or error.
   - Make `<run folder>` with `mkdir -p`. On a fresh run (not a resume), run `python3 ~/.claude/scripts/code/coder_gate.py clear`.
   - Record the phase base once at Start: run `python3 ~/.claude/scripts/code/phase_start.py --phase <plan> <N>` (omit `--phase <plan> <N>` without a plan file). Add `--new-run` for the first phase of a fresh run or `--resume` to continue a stopped phase; add `--note-from-launch` for run notes. On exit code 3 (a repeat stop: nothing changed since the last resume), end at once with the same `<run folder>/stop.md` it printed and dispatch nothing. On any other non-zero exit, STOP with its output.
   - Set the hand-back gate: run `python3 ~/.claude/scripts/code/coder_gate.py set --phase` (skip with no plan file). On a non-zero exit, STOP with its output.
   - Find the phase's line range: `rg -n '^## ' <plan>`.

   The coder's prompt, in this order:

   ```
   Implement Phase <N> of <plan>. Read it phase-scoped.
   Paths are relative to <repo root>.

   <domain_language.py output verbatim, if any>
   <if `<run folder>/run-notes.txt` exists and is non-empty, verbatim:
   Run notes from the user. They bind this run; the plan stays the spec:
   <exact text of `<run folder>/run-notes.txt`>>
   <Applicable dependency approvals and sources, if any>
   Before editing, Read only **Tradeoff decisions** in `~/.claude/skills/code/SKILL.md` (from that heading to **Plan impacts**).
   Plan text to read:
   - <plan> lines <a>-<b> (Phase <N>)
   - <plan> lines <a>-<b> (<each cited section before the first phase except Domain Language>, cited by the phase)
   - <plan> lines <a>-<b> (<each other phase the phase text cites>, cited by Phase <N>)
   - <plan> lines <a>-<b> (Testing Strategy)          (when the plan has one)
   - <plan folder>/acceptance-criteria.md (the requirements list)     (when it exists)
   The plan's other shared sections are lines 1-<first phase line>. Open one only when the phase depends on it.

   Existing files the phase names:
   - <each path the phase text names that exists, or "none">

   New files the phase names (you create them):
   - <each path it names that does not exist, or "none">

   Pattern files: an existing sibling of each new file, and the shared files those siblings import. Copy their shape: how they are laid out, and how the tests build the app and the data.
   - <for each new file, an existing file of the same kind in a sibling folder, and the test helpers it imports, or "none">

   Rules for this phase:
   1. In your first response, Read every plan range and every file above, in parallel, in that one response.
   2. Do not re-read them. Do not explore with cat, rg, grep, ls or find, except to check your diff for copies before hand-back. Open a file outside this list only for a question it does not answer, such as where a field is set or whether a helper already exists.
   3. Plan all edits first. Then make them with as many Edit and Write calls per response as you can, in parallel.
   4. <gate set:> Run the `coder-core` helper lookup on applicable edits. While working, run only the test files you changed and the named tests of the code you changed, by module. Never run whole apps, the whole suite or the base for comparison: the close does that. Do not run the plan's test commands: the gate runs lint and the changed test files at hand-back.
      <no gate:> Run the phase's checks once, after all edits, as your directives say.
   ```

   Read the plan's section list and the phase text to fill it; read no source file to fill it beyond a `ls` of a new file's folder and its sibling folders to name the pattern file. With no plan file (a plain task or a pasted plan), replace the phase line and plan lists with the original brief, not resume feedback. Keep the required **Tradeoff decisions** read. On a held-task resume, also name remaining authorized work and exclusions.

   The coder's prompt holds no stage or commit step; a commit the task asks for becomes the phase-end commit subject.

4. **After the coder's dispatch**: dispatch in the foreground and collect all reports, including incomplete replies (an id alone: wait per fork-runner's § Waiting on an Agent). In parallel, collect both before stopping or finalizing the shared gate. For every phase, a pure move or rename too:

   a. **Plan impact.** The coder's report must hold the fixed form below, or the line `PLAN-IMPACT: none`:

      ```
      PLAN-IMPACT:
        assumed: <what the plan or design says>
        found: <what the code does, with file:line>
        changes: <what in the plan this invalidates, and the options>
        acceptance_criteria: <none, or the criteria this changes>
        cause: <plan or toolkit>
        kind: <reword, cut or narrow; leave the line out when none fits>
      ```

      The header alone on its line; each key on one line, indented two spaces; one block per impact. Each block goes on the phase-end list. A report with neither: SendMessage the coder the form above once and ask for its plan impact in that form. Still none: STOP, saying the coder's plan impact is not in the fixed form after one ask, and dispatch no coder on it.

   b. **Coder open questions.** On every reply, including retries, check `OPEN QUESTIONS` and impacts against the code, task, plan, criteria and rulings. Apply **Tradeoff decisions** before requesting edits. List settled answers with their `file:line` under `Coder asks settled`. If work remains, send the answer and evidence to the coder and process the new report from a. Keep required approvals and user-only steps; report routine observations at handback.

      Finish independent work. For an implementation hold, keep the phase or plain brief, completed and pending work, rulings, and outstanding decisions in the incomplete stop. Explain the discovery, impact and decision needed.

   c. **Hand-back gate.** After all reports, run `python3 ~/.claude/scripts/code/coder_gate.py finish` once for the shared gate. Read outcomes even on exit 0. On exit 1, SendMessage only failures the responsible coder can repair; run a–b on its reply before calling `finish` again. Do not repeat a known held failure; keep failed or unverified checks open until a later check covers them.

      If there is a hold or unresolved gate failure, the phase is incomplete. On a resume that changed files, run d before the STOP; keep held work out of fixes. Otherwise STOP now. Name failed checks alongside any outstanding decisions.

      After `finish` passes, from the repo root run `python3 ~/.claude/scripts/code/phase_scope.py <plan> <N>` (no arguments without a plan file). Exit 1 or 2: STOP with its output under the usual single `To go on:` line; on a resume that changed files, run d first, as c already says. Exit 0: pass each file it lists to d as a caller note (files the phase does not name), and list them in the stop or under the phase-end block's "Material surprises or limits".

   d. **Review.** Run the review loop in `~/.claude/skills/_shared/review-loop.md` with `<repo>` the repo root, `<base>` the sha in `<run folder>/phase-base`, `<scope>` `phase`, the plan and `<N>`, and the run notes in `<run folder>/run-notes.txt` as notes. Its lane is `eng-spec` for an eng-spec plan, else `code`. Pass any held work and unresolved gate checks as caller notes, not user rulings. Make no edit in the repo until it ends.

   e. **Route its result.** Carry implementation holds and unresolved gate results into any STOP below.
      - `action: ask` → STOP. Put each ask (`id`, `file:line`, `title`, `detail`) plus `failed_check`, any blocker and nonempty `strays` in `<run folder>/stop.md` for the user to rule; never rule a user-handed ask yourself.
      - After a valid review resume with no pending review ask, if only newly authorized implementation work blocks a check, return to step 3 for that work. Keep the failure open until a covering recheck passes.
      - A blocker, a failing check, or an open finding → STOP: the phase does not end; name each reason, the open findings and each `strays` line that is not `none`. When the stop reports any applied (`fixed`) finding (especially after a review revert), check each applied finding's file against `git diff <base> -- <file>` (or read the file if untracked) and mark each finding `landed` or `not landed` (never guess).
      - If implementation is still incomplete, return to step 3 only for newly authorized work; otherwise STOP without ticking.
      - Otherwise check each applied (`fixed`) finding's file against `git diff <base> -- <file>` (or read the file if untracked) and mark it `landed` or `not landed` (never guess), report each `fixed`, `skipped`, `advisory`, and `rejected` finding in one line and each `strays` line that is not `none`, then run `python3 ~/.claude/scripts/code/phase_change_file.py` from the repo root. On exit 1, dispatch a coder with its output to file the change file, and run it again. On exit 2, STOP with its output. On exit 0, with a plan file, tick the phase with `python3 ~/.claude/scripts/code/plan_edit.py tick <plan> <N>`; with none, skip the tick. Then go to the phase end.

   Give the loop any `HELPER TRIAL:` lines from the coders as caller observations, never run notes. Put the combined line in the next stop, with or without a plan. Before the loop, combine any lines yourself on a stop. Keep them outside findings and verification.

   Summarize the coder's report: what was implemented, issues flagged, follow-up items, and the coder's `WHY:` lines grouped by file as `path:start-end — <note>` (omit when every coder reported `WHY: none`).

## Gotchas

- 2026-11-30: a coder that moves a staged file leaves the old path staged as added, beside an untracked new copy, and review misses it. Before hand-back, run `git status --short` and unstage or remove any staged path that is gone from disk.

## Task

$ARGUMENTS
