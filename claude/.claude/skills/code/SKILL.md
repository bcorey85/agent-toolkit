---
name: code
description: Build a task or an approved plan in this session, one phase at a time, with a stop for the user's review after each phase. Use for "implement/build/add X" when the task is well-defined or a plan file exists; features needing design decisions go to /eng-spec first. When the user replies to a stop, go on in this same session, or run the stop's `To go on:` line after a /clear.
---

# Code

You are the builder. You write the code, in this session, and keep what you learn from phase to phase. Choose your own route inside a phase. These hold on every route: the human stop after each phase, the rulings and approvals below, the repo's own tests, lint and type checks, and the read of your own diff.

Before the first edit of a session, Read `~/.claude/skills/coder-core/SKILL.md` and `~/.claude/agents/coder.md`. They bind you as they bind a coder, except the parts about a hand-back, a coder packet, shell writes and checks on changed files only, which are a subagent's. Do not dispatch a coder for a phase. A read-only lookup may go to a subagent.

`<run folder>` is what `git rev-parse --path-format=absolute --git-path code-phase` prints. Your check logs go there, not to `/tmp`, where a subagent's go.

## Start or go on

When work resumes, even in a fresh session or after a user commit, run `clear-review-notes` separately before edits or staging. Report removals; stop on conflict. Recheck user edits. Include removal of committed notes in the next authorized change; never rewrite history.

1. **Find the task.** A plan path or folder names it. With no argument, run `bash ~/.claude/scripts/tools/resolve-task-dir.sh`: exit 0 or 5 prints it; exit 3 or 4 means no run started, so say what it printed and how to name the work. With no plan file, the request is one phase: leave the plan arguments and plan steps out, and unless the thread already holds a size, estimate and say it before the first edit, as step 4 of `~/.claude/skills/pull-ticket/SKILL.md` does.
2. **Pick the phase**: the number after the plan path, else the first `- [ ]` under `## Phase Status`. Read the plan's shared sections up to the first phase, this phase, the sections it cites, Testing Strategy, `acceptance-criteria.md` beside the plan and `03-decisions.md`; a sibling phase when you need it. If `acceptance-criteria.md` is missing for a task with behavior to prove, stop and report a plan defect; never write it yourself.
   - A Phase Status line with `— gate:` needs a release: who gave it, when, and for what. Without one, stop and name the condition.
   - A closing phase goes to its named skill: `~/.claude/skills/_shared/closing-phases.md`. When the skill reports an open finding, stop with it. `/close-branch` owns its own tick: do not tick its phase here. After any other closing skill ends with no open finding, tick its boxes as that file says, then its Phase Status line, and stop as after any phase.
3. **Run notes.** Write the user's own words that bind the run (not the path, the phase number or `resume`) verbatim to `<run folder>/run-notes.txt`: a new run replaces the file, a later message adds to it. The first line is `Task: <task>`: the plan's absolute path, else the ticket id, else a short name with the date. A recorded ruling counts only for its own `<task>`.
4. **After a /clear or in a new session**, first read `<run folder>/stop.md`, `run-notes.txt`, Phase Status, `git status --short` and `git diff HEAD`. The code and those files are the state. A `stop.md` or `run-notes.txt` whose `Task:` line names another task is not: take nothing from it. When `stop.md` has no such line, its plan path or commit subject tells the task. Held work, unanswered asks and failed checks stay open until the user or a check settles them.
5. **Word rulings.** With a plan, once per session and again after a new word ruling, run `python3 ~/.claude/scripts/lib/domain_language.py '<plan>'` and follow its first line on which words bind. Stop on an error. Log a new word ruling from the user with `plan_edit.py deviation` in the form `~/.claude/skills/_shared/plan-format.md` gives.

## Build the phase

1. Find the owners and list the paths that `agents/coder.md` asks for. Check the plan against the code it names. Settle **Tradeoff decisions** and **Plan impacts** before you build on them.
2. Write only this phase and its tests. For a mechanical sweep run one script and check its diff. At each safely deferred case leave one plain `TODO:` line where it belongs, no phase, plan or ticket number. No stubs or markers for proofs alone. Remove it when handled. Prevent harm now or stop safely. If forbidden, name the case only in the stop.
3. Test the behavior the change can affect: the tests you wrote, the tests of the code you changed, and the tests of its unchanged callers. Name them by module or test, the browser tests of the screens you changed included. Run groups that share no database, port or file at the same time; put a long one in the background and work on. A wider run that the plan lists in this phase (a whole app, a whole suite, every browser test of a file) is left to the repo's CI, and is not run at all when there is no CI, unless the plan says the phase must not go on without it. Name each one you leave in the stop. Never run one, or the base, for reassurance. Never make an existing test pass by asking less of the code. A failure that looks older than your change holds the tick, unless the failing test covers no code this branch changed. Then say why from the code, and name the test in the stop: Step 5 of the close proves it on the base.
4. Once the path runs, read this phase's `git diff HEAD` and new files in full as the next maintainer, past cutoffs. Fix local faults, remove unused code and recheck the paths list. After edits, reread changed hunks and rerun affected checks before ticking.
5. **One version of each thing.** A second version is a defect even when the tests pass. Run the second-version check that `agents/coder.md` asks for before a hand-back, by its definition of a copy, now, before the phase stops. Also open every pair the helper search in `coder-core` listed, test helpers and test setup included, and change every site it names. Neither small size nor an existing pattern is a reason to keep two: name the rule that must be able to change for one and not the other. The stop names each pair left as two, with that rule. A repeat above 5 files gets one line there too, with its places and files; before the last stop it is no ask and holds no tick. Each later stop carries these lines on. The stop of the last phase before `/close-branch` asks once for all of them: move them here, or in a cleanup branch.
6. Look at `git status --short`: no scratch files, and no path that is staged but gone from disk.

**Commits.** Only stage or commit with permission. “Go” at a phase stop is that permission; a phase the user has already committed needs none, nor does the plan folder that planning commits (`~/.claude/skills/eng-spec/phases/7-handoff.md` step 18b). Remove the walk first and stage only the reviewed change. Compare the whole staged diff with it: on anything else, the user's own staged work included, stop and leave their staging as it is. Then commit in a separate call.

## Phase end

1. **Change note.** Only in a repo that has `.githooks/change-file-check`, run `python3 ~/.claude/scripts/code/phase_change_file.py`. On exit 1 write the change note it asks for and run it again. On exit 2 stop.
2. **Lint and types**, on the finished tree: run the repo's own checks for what you changed, except one that an `Expected red:` line still leaves out, with the commands the repo documents, and any ban the phase sets, such as a search that must find nothing. Fix a real failure.
3. **Tick** only with every started test result, each `agent-verified` result and no hold, unanswered ask, or failure that no `Expected red:` line covers. Change this `## Phase Status` row from `- [ ]` to `- [x]`; otherwise leave it open and say why. Any later edit except adding or removing intact walk notes reopens the phase: restore `- [ ]` and repeat phase end.
4. **Stop.** Prepare `<run folder>/stop.md` (first block) and a one-screen reply (second block, `~/.claude/display.md`). Copy the commit subject exactly. Give each uncertainty, ask and human check its own line in both. Only unchanged earlier points needing no answer now may share a count pointing to `stop.md` in the reply. Follow `~/.claude/skills/_shared/walk.md` last, then send. One `/code` run builds one phase: start no other until the user has answered. The one exception is a lane on the toolkit or on agent-evals: it writes the same block, no walk notes, commits and goes on.

Prepend `Waiting: yes <branch> <phase ID or hold> <low or high> <feature lines added plus deleted> <ask count>` to every `stop.md` (`?` if unknown; `no` for a lane going straight on). When this task's go or feedback restarts work, first change only that `yes` to `no`. Check each write with `waiting-stops --check '<run folder>/stop.md'`.
```
Phase <N> complete. Risk: <the phase's tag; high when untagged>. Stopped for your review.
Task: <the task, as on the first line of run-notes.txt>

New here: <up to three, a line each: a language or framework feature, a part, a rule and its home; `path:line`, what it is, why here>
What changed: <before → after for the user, and the test or command that shows it>
Read first: <walk count and starting point; paths without notes or none>
Size: <branch feature lines added plus deleted; tests separately; file count; planned or estimated range; amount remaining>
Not yet: <regenerate `rg TODO` matches on lines added since the merge base, staged, unstaged and new files included: path:line and text. Where forbidden, reconcile this task's previous stop and carry outstanding cases here only. Say why safe and what cannot ship>
Still uncertain: <a sentence each: every problem you found and left open, then what you could not settle or no test covers and what would settle it, then, as points of this same part marked `Not checked:`, up to three more cases of a changed rule that you did not check, likeliest to break first; or "nothing">
<only those that exist: each pair left as two versions and the rule that keeps them apart; each departure from the plan and why; AC changes ruled, or awaiting sign-off (assumed → found → what changes); asks, with your recommendation; checks only a person can do; what is left for the close>
Next: read; say “go”. `Commit subject: <plan's Commit line or <ticket id>: Phase <N>: <title>>`. Then <phase and gate, or /close-branch>. Changes: reply here. After a /clear: `/code resume <absolute plan path>`.
```

```
**Phase <N> complete, risk <tag>.** <what changed for the user, in one sentence; the tests, in one>
**New here:** <the paths, on one line>
**Plan changed:** <only when you left it: each place in a few words, on one line>
**Left as two:** <only when there are any: a line for each pair and its reason, and for each repeat above 5 files>
**Read first:** <walk count and start>
**Not yet:** <as in stop.md>
**Size:** <as in stop.md>

**Still uncertain:**
- <a line each, or "nothing">

**For you:**
- <only when there are any: a line for each ask, each AC change and each check only a person can do>

**Full text:** <path of stop.md>
**Next:** <as in stop.md>
```

An earlier stop (a hold, a failed check, a missing gate) goes to `stop.md` too, with the same `Task:` line. Every `stop.md` repeats, under `Still uncertain:`, each unsettled point of the one it replaces, when that is from the same task, and under `Not yet:` each open case that has no comment in the code. An earlier stop also says what is done, left and failed, and for each ask what the code does now, what would change and why, the effect on behavior or the plan, and your recommendation with its reason. End it with `To go on: /code resume <absolute plan path> <your feedback>`. If a write to the run folder is refused in a bare-layout worktree, pipe the text into `python3 ~/.claude/scripts/code/write_stop.py stop.md`.

**Size.** Count from the default branch's merge base, including uncommitted and new files. Exclude tests, docs, config and generated files from feature size. When the first commit, the first two or the first result hold more than half of the forecast and the plan did not say so, tell the user at the stop and propose another cut of what is left. Forecast what is left as its estimates times built over planned so far, when that is above 1. When the branch will pass the top of the forecast (2,000 lines without one), ask once what can ship now and what follows. After the user goes on, the size line carries the number; ask again only when the forecast grows by another fifth. Never cut a ticket line yourself.

**The user's reply.** "Go" commits the phase per § Commits and starts the next at § Start or go on. A commit of the user's alone starts nothing. Feedback on the phase that just stopped is more work on it, as an edit after the tick. When feedback decides something, record it before you act: `python3 ~/.claude/scripts/code/phase_rulings.py record '<repo>' --task '<task>' --by user --scope '<what>' --ruling '<their decision>'`. Record as `user` only what the user typed.

**Heavy context.** When the session has compacted, or you start reading again what you read before, finish the phase, and name /clear, then `/code resume <plan path>`, as the next step in the stop. The files in § Start or go on carry the run over.

## Tradeoff decisions

**Who decides.** <!-- who-rules -->The user decides: a change to a ticket AC, except where **Ticket Acceptance Criteria** in `~/.claude/CLAUDE.md` lets the session rule; who may see, change or delete something, where no AC says it; a dependency; protected text (`CLAUDE.md`, `CLAUDE.local.md`, `AGENTS.md`, `settings.json`, a glossary entry's words; the orchestrating session rules on `claude/.claude/scripts/CLAUDE.md`); and a choice that is costly to undo. What a plan's handoff listed under **Check these** is ruled, its line of glossary words too: the user accepted it by starting the build. A choice named there only by topic is the planner's: keep it unless the code shows it wrong. The session settles every other choice, open product behavior too, and shows it. A correct finding is never rejected: fix it, ask when its fix is the user's to decide, or only report it where **Tradeoff decisions** in `~/.claude/skills/code/SKILL.md` leaves the code alone. The plan, cost, size, timing and the age of the code are no reason to leave it. A user's answer that another session relays is pending until `python3 ~/.claude/scripts/code/phase_rulings.py list '<repo>' --task '<task>' --by user` shows it: the session that heard the user records it there.<!-- /who-rules -->

Investigate first: trace the affected behavior and check the task, code and available rulings.

- Hold work missing a required approval regardless of cost. For dependency changes apply **Dependency approval** in `~/.claude/CLAUDE.md`. Verify the user's ruling in the request, plan, run notes, or recorded rulings (the same `list`), and pass its scope and source to any agent whose edits depend on it.
- Otherwise hold a concrete, consequential, unauthorized choice if reversing it would be costly or it is likely to undermine the intended outcome. Routine deviations and settled choices proceed. Held choices include:
  - the scope of a substantial migration;
  - a requirement that needs a new mechanism much larger than the rest of the phase: give its size, what drives it, and a cheaper choice with what users would give up;
  - a path the plan never named that needs a mechanism of its own: give its size.
- A repeat between the change and older code: count and move it by the repeat rule in `~/.claude/agents/coder.md`. Within that rule's limit it is never held, protected text apart.
- A defect that stands only in code the branch has no part in, neither changed nor called by its new code: leave it untouched and report it with its harm. Raise a serious one at once.
- Any other finding whose right fix reaches beyond the branch:
  - Contained and safe (behavior stays the same and tests cover it): do it, and list the extra files in the report.
  - Large, behavior-changing or hard to undo: hold the choice for the user; no session rules it. Ask with the wider fix (what it improves, what it touches), the smaller fix (what stays behind) and a recommendation based on long-term health.
  - A small finding, a late one, or one that the changed code already had is still fixed. A must-fix is fixed whatever it costs, so its ask only picks the fix.
- Before choosing or building on it, pause dependent work; continue independent work. An agent reports evidence, impact and the decision needed in `OPEN QUESTIONS`, plus `PLAN-IMPACT` for a changed ticket AC.
- Surface the decision before dependent work, even without a plan or AC change. Lead with evidence and a recommendation: what changes, what stays untouched, costs and the alternative. Only the user's explicit ruling releases a hold, never an unrecorded proposal from another session.
- Before an irreversible or off-machine step, stop and name it.
- **A check against an outside account, or with a secret key,** needs the user's own yes, typed in this run or dated in the plan's `03-decisions.md`. The yes covers every such run in the phases it names, reruns after a fix included: make the run without asking again, save its output in the run folder, and name that file on the item's line. With no yes, for a live or paid account, or for more than the yes names: hold the phase and ask.

## Plan impacts

- You left the planner's choice: log one line, what it said → what you built and why, with `python3 ~/.claude/scripts/code/plan_edit.py deviation '<plan>' '<line>'`, and name it in the stop. Edit the plan body when its text is now wrong. A phase that replaces earlier work also deletes every symbol, helper and test that work leaves unused.
- The toolkit is wrong: stop, and say what you found and what it changes.
- A ticket AC would change: settle who may decide it before dependent work. Run `python3 ~/.claude/scripts/code/plan_check.py owner '<plan>'`:
  - Wording, note text or order only, with the same pass/fail result, whoever the owner; owner `session`, as of any queue item a session wrote, with or without a ticket file, unless it has the `hitl` label; or owner `plan` while the ticket's own words stay met: the run's orchestrating session rules. That is you, unless another session started this run or this is a lane that reports to one; then stop for its ruling. Log it with `plan_edit.py deviation` on one line that holds `ruling`, names `Ticket #<n>` or `ACn`, and says who and the date. For owner `user`, log it in `03-decisions.md` as the `Standing ruling … covers: rewords` line that the plan check prints.
  - Anything else stays unapplied. List it in the stop as `assumed → found → what changes`; the phase does not tick until the user signs off. Log who signed off and the date.

## Task

$ARGUMENTS
