# Lane brief

Only for reporting lanes under `~/.claude/orchestration.md` § Git. If standalone, stop reading here. One session works the lane at a time. `<orchestrating session>` is the session your brief names.

## Report only to the orchestrating session

- Send every ask for the user, every ruling you need, every command for the user and your final report to
  `<orchestrating session>` with SendMessage. Never ask in your own pane, except by the last bullet.
- Ask only for a pick that cuts or narrows an AC, needs the user, or leaves the brief's files where **Tradeoff
  decisions** in `~/.claude/skills/code/SKILL.md` does not let you go on. Build every other pick, and list it in the
  final report.
- If the user types in your pane, forward the request to `<orchestrating session>` in your own words and go on.
- When SendMessage says the orchestrating session has ended, ask the user in your own pane to name a live session
  other than this lane, record it with `python3 ~/.claude/scripts/tools/lanes.py set-orchestrator <lane> <session>`,
  and report to that session from then on. With no such session, ask the user to start or resume one.

## Phases

- Run the skills in order: `/eng-spec`, then `/code` for every phase, then `/close-branch`. Build only through `/code`.
- On the toolkit and on agent-evals, commit each phase on your branch when it passes and go on: never wait for a
  go-ahead. In any other repo stop after each phase, as `/code` does: send that stop to `<orchestrating session>` and
  wait for its go, which it gives once the user has read the phase.
- Otherwise stop only for an ask the plan cannot settle, a blocked step that has no approved path, or a failure after
  three attempts.

## Record rulings

Write each ruling `<orchestrating session>` sends you as one line in the plan's `03-decisions.md`:

`Standing ruling by <who> at <YYYY-MM-DD>: <a short paraphrase, no quote marks> covers: rewords`

Use this form only for a ruling that covers rewording criteria. Log every other ruling in the decision log with who
ruled and when, in your own words. That session records the user's answers in your repo; ask when one is missing.

## Toolkit edits

When the lane edits files under `claude/.claude/` in dotfiles:

- Before implementing a change that needs a new or changed meter scenario or bench key, send your session UUID
  to `<orchestrating session>` and wait for the target and scorer commit from a separate session. That session
  works from the Done-when. Keep held-out inputs out of the brief.
- Give each behavior change a change note in one call: `python3 ~/agent-evals/bin/build_changes.py new "<title>" --by
  claude-code/<model id> --origin <origin> --root <worktree>/docs/changes --body - <<'EOF' ... EOF` (checks, writes and rebuilds the
  bundle; see `new --help` for the note shape).
- A new or reworded rule in a skill, agent, rule file or CLAUDE.md needs rule-meter runs before it is committed:
  `~/agent-evals/bin/rule_meter.py run-all --rule <id>`. Put the per-arm counts in the change note's Result.
- For an anchored prompt file, update its row with `rule-anchors.sh list <file>`, then run `rule-anchors.sh check`.
- Never edit `settings.json`, `orchestration.md` or a CLAUDE.md, except `claude/.claude/scripts/CLAUDE.md` on that session's go-ahead. Send the proposed line to `<orchestrating session>`.
- For a hook entry in `settings.json`, send one `python3 ~/.claude/scripts/tools/settings_hook.py add|remove
  ~/.claude/settings.json ...` line that carries every key the entry has (its `--help` lists them; omit `--matcher` for
  a group with none), never JSON or an installer script.

## Checks under the memory cap

- Before `/eng-spec`, resolve and create the run folder from your lane worktree:
  `scratch=$(git rev-parse --path-format=absolute --git-path code-phase) && mkdir -p -- "$scratch"`.
- Write your run logs, research log and exit status, and checks list under that absolute path when first created.
  Use fresh names for each run. Report a path or write failure; do not use the task folder as a fallback.
- Before a heavy run, check `free -g`. Under 8 GB available, wait and tell `<orchestrating session>`.
- Where the repo's CI runs the whole suite, never run it, even when the plan orders it.

## Suites on GitHub (only when the first line of `/etc/claude-toolkit/suites-on-github` is `on`)

- The result that counts is a run of the repo's test workflow on the exact hash you pushed, completed with `success`:
  `gh run list --commit <full hash> --json databaseId,workflowName,headSha,status,conclusion`. A run that is cancelled,
  still going or on another hash does not count.
- A push that changes no path in the workflow's `on.push.paths`, such as docs only, starts no run. The branch's newest
  run counts for it when that run completed with `success` and `git diff --name-only <its headSha> <pushed hash>` lists
  no such path. Report the run id and both hashes. With no such run, ask `<orchestrating session>`; never push a commit only to
  start one.

## Final report

At branch end, once the checks of `/close-branch` pass, commit, and push what its Step 7 has not pushed:
`python3 ~/.claude/scripts/tools/push_branch.py <worktree>`.
Then send `<orchestrating session>` one message: the branch, the head hash, `/close-branch` done or why not, the result of the repo's non-negotiables check, if it has one, the checks and CI run with their failures, or that nobody ran the suite, the items closed,
the items dropped with a reason each, and every ask still open.
