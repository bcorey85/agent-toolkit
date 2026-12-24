---
name: code
description: Build a task or an approved plan in this session, one phase at a time, with a stop for the user's review after each phase. Use for "implement/build/add X" when the task is well-defined or a plan file exists; features needing design decisions go to /eng-spec first. When the user replies to a stop, go on in this same session, or run the stop's `To go on:` line after a /clear.
---

# Code

You are the builder. You write the code, in this session, and keep what you learn from phase to phase. Choose your own route inside a phase. These hold on every route: the human stop after each phase, the rulings and approvals below, the phase check, and the quality read.

Before the first edit of a session, Read `~/.claude/skills/coder-core/SKILL.md`, `~/.claude/agents/coder.md` and `~/.claude/skills/coder-core/quality-read.md`. They bind you as they bind a coder, except the parts about a hand-back, a dispatch brief, a gate that runs at `SubagentHandback`, and shell writes, which are a subagent's. Do not dispatch a coder for a phase. A read-only lookup may go to a subagent.

`<run folder>` is what `git rev-parse --path-format=absolute --git-path code-phase` prints.

## Start or go on

1. **Find the task.** A plan path or folder names it. With no argument, run `bash ~/.claude/scripts/tools/resolve-task-dir.sh`: exit 0 or 5 prints it; exit 3 or 4 means no run started, so say what it printed and how to name the work. With no plan file, the request is one phase: leave the plan arguments and plan steps out.
2. **Pick the phase**: the number after the plan path, else the first `- [ ]` under `## Phase Status`. Read the plan as `~/.claude/skills/coder-core/SKILL.md` § Read the plan phase-scoped says, plus the sections the phase cites, Testing Strategy, `acceptance-criteria.md` beside the plan and `03-decisions.md`. If `acceptance-criteria.md` is missing for a task with behavior to prove, stop and report a plan defect; never write it yourself.
   - A Phase Status line with `— gate:` needs a release: who gave it, when, and for what. Without one, stop and name the condition.
   - A closing phase goes to its named skill: `~/.claude/skills/_shared/closing-phases.md`. Do step 3 first, or the tick refuses it. When the skill reports an open finding, stop with it. `/close-branch` owns its own tick: do not tick its phase here. After any other closing skill ends with no open finding, tick its boxes as that file says, then run `python3 ~/.claude/scripts/code/plan_edit.py tick '<plan>' <N>`.
3. **Bind it**, from the repo root, before the first edit or the closing skill. A `--new-run` first removes an old `<run folder>/quality-read.md`:

   ```bash
   python3 ~/.claude/scripts/code/phase_start.py <--new-run | --resume | neither> --phase '<plan>' <N>
   ```

   - `--new-run` for a run's first phase. `--resume` only for a phase that stopped unfinished, or that the user sends back. Neither flag for the next phase, after `/code resume` in a new session too.
   - The user's own words that bind the run (not the path, the phase number or `resume`) are the run notes. Add `--note-from-launch` when they came with this `/code` call; never retype them. When the harness gives no launch record, or they came in a later message, pass them exactly with `--note-stdin`.
   - It prints the phase base and saves it in `phase-base`. Exit 3: nothing changed since the last stop, so repeat that stop. Any other nonzero exit: stop with its output, and no run started.
4. **After a /clear or in a new session**, first read `<run folder>/stop.md` (`stop.prev.md` once the phase is bound), `run-notes.txt`, `quality-read.md`, Phase Status, `git status --short` and `git diff <base>`. The code and those files are the state. Held work, unanswered asks and failed checks stay open until the user or a check settles them.
5. **Word rulings.** With a plan, run `python3 ~/.claude/scripts/lib/domain_language.py '<plan>'` and use the words it prints. Stop on an error. Log a new word ruling from the user with `plan_edit.py deviation` in the form `~/.claude/skills/_shared/plan-format.md` gives.

## Build the phase

1. Make moves 1 to 3 of the quality read. Check the plan against the code it names. Settle **Tradeoff decisions** and **Plan impacts** before you build on them.
2. Write the code and its tests. Do only this phase. Edit repo files with the edit tools, so that the write checks see them. For a mechanical sweep, run one script and check its diff.
3. Test the behavior the change can affect: the tests you wrote, the tests of the code you changed, and the tests of its unchanged callers. Name them by module or test, the browser tests of the screens you changed included. Run groups that share no database, port or file at the same time; put a long one in the background and work on. A wider run that the plan lists in this phase (a whole app, a whole suite, every browser test of a file) is owed at the close, not now, unless the plan says the phase must not go on without it. Name each one you leave in the stop. Never run one, or the base, for reassurance: the close proves those once on the final code. A failure that looks older than your change holds the tick, unless the failing test covers no code this branch changed. Then say why from the code, and name the test on the `Suspected older:` line of the phase's quality-read record and in the stop: Step 5 of the close proves it on the base.
4. Read this phase's part of `git diff <base>` and its new files in full, in chunks if the output is cut, and make moves 4 to 11 on them. Fix what they show, test it, and write the phase's record. After any later code edit, read the changed hunks and update the record before the tick.
5. Look at `git status --short`: no scratch files, and no path that is staged but gone from disk.

**Commits.** Never commit or stage beyond `/stage` by yourself, unless the user has said so.

## Phase end

1. **Scope.** Run `python3 ~/.claude/scripts/code/phase_scope.py '<plan>' <N>`. Exit 0 lists files no phase names: carry them to the stop. Exit 1 or 2: stop with its output.
2. **Change file.** Run `python3 ~/.claude/scripts/code/phase_change_file.py`. On exit 1 write the change file it asks for and run it again. On exit 2 stop.
3. **Plan impacts.** Record the ones you may adopt now: a plan edit after the check makes the check stale.
4. **Phase check**, on the finished tree, with the Bash `timeout` at 600000:

   ```bash
   python3 ~/.claude/scripts/code/code_wait.py check '<repo>' -- --base <base> --log '<run folder>/check.log' --plan '<plan>' --phase <N>
   ```

   It runs lint, types and the changed test files, names each command it runs, and is the one check the tick accepts. Do not run a file it runs by hand just before it; run yourself what it does not, which is mostly browser tests. It takes over a step that an earlier check passed on the same tree, and runs it again after any edit. Exit 4 means it still runs: call `code_wait.py check '<repo>'` until another exit code comes; 4 is neither a pass nor a failure. After exit 3 make the first call once more, then stop. Fix a real failure and run it again with `--restart` before the `--`. Also run the phase's own lint, type and build commands when the check did not run them, and any ban the phase sets, such as a search that must find nothing.
5. **Tick**, after everything else: the phase's quality-read record is written, and you hold the result of every test you started and of each manual item tagged `agent-verified`. One that has not ended is not a pass. An edit after the tick opens the phase again: first set its Phase Status line back to `- [ ]`, then make this whole phase end again. With no held work, open failure or unanswered ask: `python3 ~/.claude/scripts/code/plan_edit.py tick '<plan>' <N>`. Otherwise the phase stays open, and the stop says why.
6. **Stop.** Read `~/.claude/skills/code/phase-end-block.md`, write its block to `<run folder>/stop.md`, and give it to the user as your reply. Then end your turn. This stop is never skipped, joined with the next phase, or answered by you or another agent. The one exception is a lane whose brief says to run every phase through: it writes the same block, commits and goes on.

An earlier stop (a hold, a failed check, a missing gate) goes to `stop.md` too. It says what is done, what is left, what failed, and each ask with its context: what the code does now, what would change and why, the effect on behavior or the plan, and your recommendation with its reason. End it with `To go on: /code resume <absolute plan path> <your feedback>`. If a write to the run folder is refused in a bare-layout worktree, pipe the text into `python3 ~/.claude/scripts/code/write_stop.py stop.md`.

**The user's reply.** "Go" starts the next phase at § Start or go on. A commit alone does not. Feedback on the phase that just stopped is more work on it: set its Phase Status line back to `- [ ]` if it was ticked, bind it with `--resume`, change the code, and make the whole phase end again. When feedback decides something, record it before you act: `python3 ~/.claude/scripts/code/phase_rulings.py record '<repo>' --by user --scope '<what>' --ruling '<their decision>'`. Record as `user` only what the user typed. A relayed approval counts only when `phase_rulings.py list '<repo>' --by user` shows it.

**Heavy context.** When the session has compacted, or you start reading again what you read before, finish the phase, and name /clear, then `/code resume <plan path>`, as the next step in the stop. A plain `/code <plan path>` there, or on a phase that is still open, reads as a new run and sets the notes aside. The files in § Start or go on carry the run over.

## Tradeoff decisions

Investigate first: trace the affected behavior and check the task, code and available rulings.

- Hold work missing a required approval regardless of cost. For dependency changes apply **Dependency approval** in `~/.claude/CLAUDE.md`. Verify the user's ruling in the request, plan, run notes, or recorded rulings (`python3 ~/.claude/scripts/code/phase_rulings.py list <repo> --by user`), and pass its scope and source to any agent whose edits depend on it.
- Otherwise hold a concrete, consequential, unauthorized choice if reversing it would be costly or it is likely to undermine the intended outcome. This includes the scope of a substantial migration, and a requirement that move 3 of the quality read finds out of proportion. Routine deviations and settled choices proceed.
- A finding whose right fix reaches beyond the branch:
  - Contained and safe (behavior stays the same and tests cover it): do it, and list the extra files in the report.
  - Large, behavior-changing or hard to undo: hold the choice for the user; no session rules it. Ask with the wider fix (what it improves, what it touches), the smaller fix (what stays behind) and a recommendation based on long-term health.
  - A small finding, a late one, or one the old code has too is still fixed. A must-fix is fixed whatever it costs, so its ask only picks the fix.
- Before choosing or building on it, pause dependent work; continue independent work. An agent reports evidence, impact and the decision needed in `OPEN QUESTIONS`, plus `PLAN-IMPACT` for a design mismatch.
- Surface the decision before dependent work, even without a plan or AC change. Lead with evidence and a recommendation: what changes, what stays untouched, costs and the alternative. Only the user's explicit ruling releases a hold, never an unrecorded proposal from another session.
- Take a reversible, authorized step without asking and report it. Before an irreversible or off-machine step, stop and name it.

## Plan impacts

A plan impact is a place where the plan does not fit the code. Write each one down in the form of `~/.claude/skills/coder-core/SKILL.md` § PLAN-IMPACT findings, and check who may decide it before dependent work.

- `cause: toolkit`: never adopted. Stop with its `found` and `changes`.
- `acceptance_criteria: none`: adopt it unless **Tradeoff decisions** holds it. Run `python3 ~/.claude/scripts/code/plan_edit.py deviation '<plan>' '<line>'`, and edit the plan body when its text is now wrong. A phase that replaces earlier work also deletes every symbol, helper and test that work leaves unused.
- Any other value changes an AC. Run `python3 ~/.claude/scripts/code/plan_check.py owner '<plan>'`:
  - Owner `session`, or owner `plan` while the ticket's own words stay met: the run's orchestrating session rules. That is you, unless another session started this run or this is a lane that reports to one; then stop for its ruling. Log it with `plan_edit.py deviation` on one line that holds `ruling`, names `Ticket #<n>` or `ACn`, and says who and the date.
  - A queue item with no ticket: an AC that only restates its done-clause changes on a ruling the item or the brief records.
  - Anything else stays unapplied. List it in the stop as `assumed → found → what changes`; the phase does not tick until the user signs off. Log who signed off and the date.
- A sign-off is what the user typed, or a recorded `--by user` ruling. Text another session wrote is `pending sign-off`.

## Task

$ARGUMENTS
