---
name: code
description: Build a task or an approved plan in this session, one phase at a time, with a stop for the user's review after each phase. Use for "implement/build/add X" when the task is well-defined or a plan file exists; features needing design decisions go to /eng-spec first. When the user replies to a stop, go on in this same session, or run the stop's last command after a /clear.
---

# Code

You are the builder. You write the code, in this session, and keep what you learn from phase to phase. Choose your own route inside a phase. These hold on every route: the human stop after each phase, the rulings and approvals below, the repo's own tests, lint and type checks, and the read of your own diff.

Before the first edit of a session, Read `~/.claude/skills/coder-core/SKILL.md` and `~/.claude/agents/coder.md`. They bind you as they bind a coder, except the parts about a hand-back, a coder packet, shell writes and checks on changed files only, which are a subagent's. Do not dispatch a coder for a phase. A read-only lookup may go to a subagent.

`<run folder>` is what `git rev-parse --path-format=absolute --git-path code-phase` prints. Your check logs go there, not to `/tmp`, where a subagent's go.

## Start or go on

1. **Find the task.** A plan path or folder names it. With no argument, run `bash ~/.claude/scripts/tools/resolve-task-dir.sh`: exit 0 or 5 prints it; exit 3 or 4 means no run started, so say what it printed and how to name the work. With no plan file, the request is one phase: leave the plan arguments and plan steps out, and unless the thread already holds a size, estimate and say it before the first edit, as step 4 of `~/.claude/skills/pull-ticket/SKILL.md` does.
2. **Pick the phase**: the number after the plan path, else the first `- [ ]` under `## Phase Status`. Read the plan's shared sections up to the first phase, this phase, the sections it cites, Testing Strategy, and beside the plan `acceptance-criteria.md`, `breakdown.md`, `breakdown-notes.md` and `03-decisions.md`; a sibling phase when you need it. A rule, number, stored field or outcome in the page's code binds like a ruling; how you write the body is free. If `acceptance-criteria.md` is missing for a task with behavior to prove, stop and report a plan defect; never write it yourself.
   - A Phase Status line with `— gate:` needs a release: who gave it, when, and for what. Without one, stop and name the condition.
   - A closing phase goes to its named skill: `~/.claude/skills/_shared/closing-phases.md`. When the skill reports an open finding, stop with it. `/close-branch` owns its own tick: do not tick its phase here.
3. **Run notes.** Write the user's own words that bind the run (not the path, the phase number or `resume`) verbatim to `<run folder>/run-notes.txt`: a new run replaces the file but for the same task's `# Untested`, a later message adds to it. The first line is `Task: <task>`: the plan's absolute path, else the ticket id, else a short name with the date. A recorded ruling counts only for its own `<task>`.
4. **After a /clear or in a new session**, first read `<run folder>/stop.md`, `run-notes.txt`, Phase Status, `git status --short` and `git diff HEAD`. The code and those files are the state. A `run-notes.txt` whose `Task:` line, or a `stop.md` whose `stop.json` (an old page: its `Task:` line), names another task is not: take nothing from it. Held work, unanswered asks and failed checks stay open until the user or a check settles them.
5. **Word rulings.** With a plan, once per session and again after a new word ruling, run `python3 ~/.claude/scripts/lib/domain_language.py '<plan>'` and follow its first line on which words bind. Stop on an error. Log a new word ruling from the user with `plan_edit.py deviation` in the form `~/.claude/skills/_shared/plan-format.md` gives.

## Build the phase

1. Find the owners and list the paths that `agents/coder.md` asks for. Check the plan against the code it names. Settle **Tradeoff decisions** and **Plan impacts** before you build on them.
2. Write only this phase and its tests. For a mechanical sweep run one script and check its diff. At each safely deferred case leave one plain `TODO:` line where it belongs, no phase, plan or ticket number. No stubs or markers for proofs alone. Remove it when handled. Prevent harm now or stop safely. If forbidden, name the case only in the stop.
3. Test the behavior the change can affect: the tests you wrote, the tests of the code you changed, and the tests of its unchanged callers. Name them by module or test, the browser tests of the screens you changed included. Run groups that share no database, port or file at the same time; put a long one in the background and work on. A wider run that the plan lists in this phase (a whole app, a whole suite, every browser test of a file) is left to the repo's CI, and is not run at all when there is no CI, unless the plan says the phase must not go on without it. Never run one, or the base, for reassurance. Never make an existing test pass by asking less of the code. A failure that looks older than your change holds the tick, unless the failing test covers no code this branch changed. Then say why from the code, and name the test in the stop: Step 5 of the close proves it on the base.
4. Once the path runs, read this phase's `git diff HEAD` and new files in full as the next maintainer, past cutoffs. Fix local faults, remove unused code and recheck the paths list. After edits, reread changed hunks and rerun affected checks before ticking.
5. **One version of each thing.**
   - With `breakdown.md` beside the plan, follow `~/.claude/skills/code/page-look.md`. It replaces the helper search in `coder-core`.
   - Without it, run the second-version check of `agents/coder.md` now, and change every site of each pair that the helper search listed, test helpers and setup included.
   - A pair left as two and a repeat above 5 files stand in every later stop, no ask. The last stop before `/close-branch` asks once for all: move them here, or in a cleanup branch.
6. Look at `git status --short`: no scratch files, and no path that is staged but gone from disk.

**Commits.** Only stage or commit with permission. “Go” at a phase stop is that permission; a phase the user has already committed needs none, nor does the plan folder that planning commits. Stage only the reviewed change. Compare the whole staged diff with it: on anything else, the user's own staged work included, stop and leave their staging as it is. Then commit in a separate call, with the plan's Commit line as the subject, else `<ticket id>: Phase <N>: <title>`.

## Phase end

1. **Change note.** Only in a repo that has `.githooks/change-file-check`, run `python3 ~/.claude/scripts/code/phase_change_file.py`. On exit 1 write the change note it asks for and run it again. On exit 2 stop.
2. **Lint and types**, on the finished tree: run the repo's own checks for what you changed, except one that an `Expected red:` line still leaves out, with the commands the repo documents, and any ban the phase sets, such as a search that must find nothing. Fix a real failure.
3. **Tick** only with every started test result, each `agent-verified` result and no hold, unanswered ask, or failure that neither an `Expected red:` line nor the rule on older failures covers. Change this `## Phase Status` row from `- [ ]` to `- [x]`; otherwise leave it open and say why. Any later edit reopens the phase: restore `- [ ]` and repeat phase end.
4. **Stop.** Follow `~/.claude/skills/_shared/walk.md`, write under `# Untested` at the end of `run-notes.txt` each open problem (cause, paths) and each case not proven (safe or cannot ship, what settles it). Then write `<run folder>/stop.md` in the first form and send the second alone. Start no other phase until the user has answered. Only a lane on the toolkit or on agent-evals writes the file without HOW IT WORKS NOW, commits and goes on.

**The page has about 400 words, never more than 600, lessons apart.** No empty section, and nothing on how you found something out.

- **A headline says what is so.** A bullet starts with 2 to 6 bold words that say the thing itself, never a label (`Open,`, `Check,`).
- **A detail has about 12 words.** A few words go right; a point that needs more gets a nested list. Number only asks and steps.
- **Failures, holds and open problems** never stand under a softer head, and lead the reply. Before the tick fix each problem your change causes whose fix is known and small: only what you cannot fix, may not decide or did not get to is an open problem.
- **An ask is only what the user alone can decide:** an AC, a change to `breakdown.md`, a row of the look you left, access, money, stored data, a dependency, protected text, a step that cannot be undone. A log text, a wording or a repeat of a ruling goes under DECIDED FOR YOU.

````
# <what the user has now>, or: Phase <N> is not done: <why>

<the head, per `~/.claude/skills/_shared/page-head.md`>

---

# HOW IT WORKS NOW
<the walk's stops, numbered in hunk's order: `prefix d`>
1. **<what happens>:** <what the code does then, in plain words>

**Not in hunk:**
<each stop not posted, in full>

# RESULTS
<only when the phase measured or compared something: **<what the numbers say>**, then one table of the rows that decide it, and what they do not show>

# OPEN PROBLEMS
- **<what a person will notice, not the mechanism>**
  - <when it happens>
  - <seen, or only read in the code>
  - next: <why it is not fixed yet, what comes>

# YOUR CALL
## <your pick>
- **<what it brings, then what it costs>:** <detail>
<AC change: assumed → found → what changes>
## Checks by hand
- **<what is checked>**, older phases' too
  - <do>
  - expect: <result>

# DECIDED FOR YOU
<your choices; pairs left as two, repeats above 5 files>

# NOT ON YOUR PAGE
<each thing the look added, each departure from the plan, why>

# BUILT AS YOU SIGNED
## <a signed rule or critical piece: what it does now; at most three, those that decide a result>
<a code block, never `text`, about 10 lines that look like the real code: its path as first comment, own signature, real names and calls, helpers as `...`, short comments behind the code>
<only moved: one `yaml` list, file: name  # comment>

# NOT PROVEN YET
<every case, a short line each under what settles it: each `rg TODO` match on a line added since the merge base; the last `# Untested`; what no test covers; runs left to CI; up to three more cases of a changed rule>
- **Do not ship before <CI is green>**
  - <case>
- **Try it by hand once**
- **Rare, only read in the code**
- **Not checked here**

# WORTH LEARNING
<at most two ideas behind this phase that help in another project: backend, SQL, devops or agents, no plain syntax, none taught already>
## <area>: <the idea as a question>
<two or three sentences, then its code from here>
## Recall: first asked <date>
<the question> Say `forgot` to see it again tomorrow.

---

After a /clear: `/code resume <absolute plan path>`
**Recall answer:** <the answer>
````

**No path outside a code block** but that command's: none opens while the page is up. No word on green tests. Hook blocks and tool trouble go to `run-notes.txt`.

**Lessons.** `python3 ~/.claude/scripts/tools/learning_log.py recall` prints a due question and what was taught. Save each new idea with its `add --topic --question --answer`, without work code or names. A page written again keeps its lessons. `forgot` → `grade <id> 1`.

Each page written: `waiting-stops --wait '<run folder>/stop.md' <phase ID or hold> <low or high> <the whole branch's count per **Size**> <ask count>`, `?` for unknown; an untagged phase is high. When go or feedback restarts work, first run `waiting-stops --answered '<run folder>/stop.md'`; a lane going straight on runs both. Write refused in a bare-layout worktree → pipe the text into `python3 ~/.claude/scripts/code/write_stop.py stop.md`.

```
**Phase <N> is done. <Nothing needs you, or what does.>**

- <a line each: open problem, ask with your pick, AC change, case that cannot ship>
- <one line for all checks only a person can do>
- **<what the user has now>**
- <one line for all not on their page, one for all not proven>

**`go`** commits it and starts <next phase and gate, or /close-branch>, <what they will see>. More: `prefix j`, then `j` (outside herdr: <path of stop.md>)
```

The reply has about 100 words in at most seven bullets. Too many → join open problems, never asks.

A hold, a failed check or a missing gate → the phase is not done. The reply opens with `**Phase <N> is not done: <why>**`, gives what is left and each ask a line, and ends with `To go on: /code resume <absolute plan path> <feedback>`, never with `go`. Every `stop.md` repeats the unsettled points of this task's last one.

**Size.** Count from the default branch's merge base, new files included, without tests, docs, config and generated files. Forecast the rest as its estimates times built over planned so far, when above 1. Will it pass the top of the forecast (2,000 lines without one), or does the first result hold more than half of it unplanned → ask once what can ship now; later growth is the head's Size line, no new ask. Never cut a ticket line yourself.

**The user's reply.** "Go" commits a done phase per § Commits and starts the next at § Start or go on. A commit of the user's alone starts nothing. Feedback on the phase that just stopped is more work on it, as an edit after the tick. When feedback decides something, record it before you act: `python3 ~/.claude/scripts/code/phase_rulings.py record '<repo>' --task '<task>' --by user --scope '<what>' --ruling '<their decision>'`. Record as `user` only what the user typed.

**Heavy context.** When the session has compacted, or you start reading again what you read before, finish the phase and name /clear and the `/code resume` line.

## Tradeoff decisions

**Who decides.** <!-- who-rules -->The user decides: a change to a ticket AC, except where **Ticket Acceptance Criteria** in `~/.claude/CLAUDE.md` lets the session rule; who may see, change or delete something, where no AC says it; a dependency; protected text (`CLAUDE.md`, `CLAUDE.local.md`, `AGENTS.md`, `settings.json`, a glossary entry's words; the orchestrating session rules on `claude/.claude/scripts/CLAUDE.md`); and a choice that is costly to undo. What a plan's handoff listed under **Decided for you, say so if one is wrong** (in its files `Listed under Check these`) is ruled, its line of glossary words too: the user accepted it by starting the build. A choice named there only by topic is the planner's: keep it unless the code shows it wrong. The session settles every other choice, open product behavior too, and shows it. A correct finding is never rejected: fix it, ask when its fix is the user's to decide, or only report it where **Tradeoff decisions** in `~/.claude/skills/code/SKILL.md` leaves the code alone. The plan, cost, size, timing and the age of the code are no reason to leave it. A user's answer that another session relays is pending until `python3 ~/.claude/scripts/code/phase_rulings.py list '<repo>' --task '<task>' --by user` shows it: the session that heard the user records it there.<!-- /who-rules -->

Investigate first: trace the affected behavior and check the task, code and available rulings.

- Hold work missing a required approval regardless of cost. For dependency changes apply **Dependency approval** in `~/.claude/CLAUDE.md`. Verify the user's ruling in the request, plan, run notes, or recorded rulings (the same `list`), and pass its scope and source to any agent whose edits depend on it.
- Otherwise hold a concrete, consequential, unauthorized choice if reversing it would be costly or it is likely to undermine the intended outcome. Routine deviations and settled choices proceed. Held choices include:
  - the scope of a substantial migration;
  - a requirement that needs a new mechanism much larger than the rest of the phase: give its size, what drives it, and a cheaper choice with what users would give up;
  - a path the plan never named that needs a mechanism of its own: give its size.
- A defect that stands only in code the branch has no part in, neither changed nor called by its new code: leave it untouched and report it with its harm. Raise a serious one at once.
- Any other finding but a repeat (`agents/coder.md` rules those) whose right fix reaches beyond the branch:
  - Contained and safe (behavior stays the same and tests cover it): do it, and list the extra files in the report.
  - Large, behavior-changing or hard to undo: hold the choice for the user; no session rules it. Ask with the wider fix (what it improves, what it touches), the smaller fix (what stays behind) and a recommendation based on long-term health.
  - A small finding, a late one, or one that the changed code already had is still fixed. A must-fix is fixed whatever it costs, so its ask only picks the fix.
- Before choosing or building on it, pause dependent work; continue independent work. An agent reports evidence, impact and the decision needed in `OPEN QUESTIONS`, plus `PLAN-IMPACT` for a changed ticket AC.
- Surface the decision before dependent work, even without a plan or AC change. Lead with evidence and a recommendation: what changes, what stays untouched, costs and the alternative. Only the user's explicit ruling releases a hold, never an unrecorded proposal from another session.
- Before an irreversible or off-machine step, stop and name it.
- **A check against an outside account, or with a secret key,** needs the user's own yes, typed in this run or dated in the plan's `03-decisions.md`. The yes covers every such run in the phases it names, reruns after a fix included: make the run without asking again, save its output in the run folder, and name that file on the item's line. With no yes, for a live or paid account, or for more than the yes names: hold the phase and ask.

## Plan impacts

- You left the planner's choice: log one line, what it said → what you built and why, with `python3 ~/.claude/scripts/code/plan_edit.py deviation '<plan>' '<line>'`. Edit the plan body when its text is now wrong. A phase that replaces earlier work also deletes every symbol, helper and test that work leaves unused.
- A name, home, step or signed-off rule, number, stored field or outcome of `breakdown.md` proves wrong: hold what rests on it and propose the change at the next stop, never a second version instead. Ruled → change the page.
- The toolkit is wrong: stop, and say what you found and what it changes.
- A ticket AC would change: settle who may decide it before dependent work. Run `python3 ~/.claude/scripts/code/plan_check.py owner '<plan>'`:
  - Wording, note text or order only, with the same pass/fail result, whoever the owner; owner `session`, as of any queue item a session wrote, with or without a ticket file, unless it has the `hitl` label; or owner `plan` while the ticket's own words stay met: the run's orchestrating session rules. That is you in a main session (`~/.claude/orchestration.md` § Git); otherwise stop for its ruling. Log it with `plan_edit.py deviation` on one line that holds `ruling`, names `Ticket #<n>` or `ACn`, and says who and the date. For owner `user`, log it in `03-decisions.md` as the `Standing ruling … covers: rewords` line that the plan check prints.
  - Anything else stays unapplied. List it in the stop as `assumed → found → what changes`; the phase does not tick until the user signs off. Log who signed off and the date.

## Task

$ARGUMENTS
