---
name: hillclimb
description: Reads a session and its subagents, and queues the Claude toolkit fixes that would have made it go better. When it hands back, save its report whole in a file and show it as `~/.claude/display.md` says; the fork already queued the toolkit candidates.
context: fork
disable-model-invocation: true
allowed-tools: [Bash, Read, Glob, Grep, Skill, Agent]
---

# Hillclimb — fixes to the environment from a session and its subagents

Every change to the toolkit is the user's call: queue the candidates that clear the bar in `## Queue`, log each and count the skipped ones. The toolkit is `~/dotfiles/claude/.claude/` and `~/agent-evals/`; a fix that lands only in the session's project repo goes in the report's `Project repo` list, never to `gh_queue.py`.

## Input

$ARGUMENTS

- First load `toolkit-writing`. Judge every steering file you read by its terms.
- An orchestrating session has the same bar as one that took one ticket to done.
- No argument: the current session and each lane it started, with their subagents. In Antigravity CLI (`agy`), pass the conversation ID to `hillclimb_reads.py list <conversation-id>`; it finds child `invoke_subagent` conversations too.
- Session or conversation ids: those sessions with their subagents.

## Read the run

1. Run `python3 ~/.claude/scripts/tools/hillclimb_reads.py list`, with the session ids when you have them. When one is still open, pass `--until $(date -u +%Y-%m-%dT%H:%M:%SZ)`, so the run can finish. It prints the run id and the groups.
2. Run `python3 ~/agent-evals/bin/tao_scoreboard.py --json` and take every entry of `collapse_candidates`; a list is null when that repo could not be read. Write each path in its live form: `~/.claude/<rest>` for `claude/.claude/<rest>` of dotfiles, `~/agent-evals/<path>` for agent-evals.
3. Run `python3 ~/.claude/scripts/tools/hillclimb_waste.py <run>` with one `--collapse-file <live path>` for each candidate. It saves each line as a `mechanical` moment, whose file, row and target stand for its quote. A `collapse` line is a transcript's first call that names that file. You decide whether a repeat was needed; ask the readers of that transcript's pages. Keep the harness lines apart. On an exit above 0, report its message and go on.
4. Dispatch one `general-purpose` agent with `model: sonnet` for each group, all in one message (or `invoke_subagent` with `TypeName: self` and `Model: flash` or `inherit` in `agy`). Its prompt is one line: `Read ~/.claude/skills/hillclimb/reader-brief.md and follow it for run <run> group <group>.`
5. When the readers are back, run `hillclimb_reads.py check <run>`. Then, in one message, dispatch a new reader on each group with unread pages and, after a new item or a page in group `none`, on each new group that `list --run <run>` prints. Ask the reader of a group with no moments list to save it with `SendMessage` (`send_message` in `agy`); when it is gone, dispatch a new one.
6. Run `check` again: done at exit 0. Still 1 after one round of new readers: the run is incomplete.

Never open a transcript of the run yourself, by page, script, `jq` or `rg`, except through `hillclimb_waste.py`. When a moment needs more than its line gives, ask the reader of its `group`.

## Find the moments

Read the moments file `check` names. Merge two lines only when they are about one event. Add each moment you see across the run with `hillclimb_reads.py moments <run> run`: `page` is null, and file, row and quote are those of a moment in the file.

Waste comes first, by the kinds of `~/.claude/skills/hillclimb/reader-brief.md`. Every other moment is a `defect`: first its defects in the work, then:

- a mistake a tool could have caught, found late or by the user
- a reviewer pass that missed a judgment-call mistake
- a fact the agent could not reach (a log, a service, a machine)

A cost repeated over many turns is one moment that lists every turn. Drop any candidate not tied to a moment with its transcript file, row and quote; a finding from the environment cites its file and line.

## Read the environment

Before you place a fix, read:

- Its checks: `settings.json` hooks, `scripts/gates/`, toolkit tests. One that did not run, or is broken, is the finding.
- Run `python3 ~/.claude/scripts/tools/hillclimb_session_waste.py --days 7` for this machine's recurring context cost, and put forward its largest toolkit causes.
- For each steering file that `check` marks over 150 lines, list the lines a check or a reviewer rule could hold, and the no-ops. Save them with `hillclimb_reads.py steering <run>`, one JSON line per file on stdin: `{"file": ..., "check_lines": [...], "no_op_lines": [...]}`, or `{"file": ..., "none": true}`. It exits 1 until each marked file has an answer.

## Place each fix

A mechanical mistake gets a check. Only a judgment call gets prose.

| Moment | Fix |
| --- | --- |
| Slow lookup | A pointer in a toolkit file the agent already reads |
| Mechanical mistake (wrong API, path, import shape, command form, file location) | A check: gate under `scripts/gates/`, test under `tests/`, lint rule |
| Judgment-call miss | A rule in the text that makes the thing: the planner's (`architect-core`), the builder's (`coder-core`, `agents/coder.md`) or a `rules/*.md` file. A reviewer's rule comes last, never CLAUDE.md |
| A check exists but did not run | Wire it (`settings.json` hook, `tests/run.sh`, CI); never build a second one |
| Expensive tool call | Streamline or replace the tool or script |
| No-op rule line | A shorter line, or a cut under the cut rule below, tested with `~/agent-evals/bin/rule_meter.py` |
| Fact out of reach | Widen access (tee a log to a file, a read-only command) |
| Large steering file | Move its lines into a check or the file of the agent that acts on them; keep only pointers |
| Stage or pass that changed nothing | A cheaper step, or a cut under the cut rule below, benched as a removal round |
| Step in the wrong owner | Move it, in the skill or `orchestration.md` |
| Model or context mismatch | Change the agent's `model`, what its brief carries, or the loop's interval |
| User correction, repeated instruction or unclear message | Name the steering line that failed (`file:line`), or `no steering line`. A line that was not followed: a check, a reword, or a cut under the cut rule below, never a second copy |
| Stop for the user or a ruling | Let the session rule in the skill that stopped, or make the step a script |

**The cut rule.** A cut takes out or merges away a stage, rule, agent or step. A cheaper step (a smaller model, a narrower input, a shorter text) is a fix, not a cut. Name a cut, in any list, only with a work-log count behind it:

- Count the component's rows under `~/agent-evals/data-ingest/`, and put the file and the count on the cut's line.
- No rows, or no such folder: write `<component>: the work logs cannot answer` under the lists, and name no cut of it.

## Queue

Never ask the user which to queue. For each toolkit candidate run `python3 ~/agent-evals/bin/gh_queue.py prior "<title, no backticks or $>"`. `~/agent-evals` missing: queue nothing and say so in the log.

Judge each moment by normal daily work: one or two sessions, one ticket each. Skip it when one of these holds, and do not log it by the global CLAUDE.md § Bugs and Inefficiencies You Notice either:

- Only one repo or a fleet of parallel sessions triggers it, however often or costly it was.
- It is a one-time model slip that no toolkit part caused.

A candidate clears the bar when one of these holds (skip the rest):

- The moment wasted something, and its cause is a toolkit part that a normal session loads or runs. One sighting is enough.
- It is a cut with a work-log count behind it.
- The moment lost work, wrote a wrong record or let a defect through unseen.
- The fix is a few lines, the moment stops or misleads a normal run, and it is seen twice or fires on every run.

Queue at most 7, collapse items apart, in the order of the log below. Count the rest under `Skipped` as `over the limit <n>`.

When a candidate's `same idea` match is still open:

- It clears the bar → record a sighting with `python3 ~/agent-evals/bin/gh_queue.py progress <num> "Sighting: <price line or unpriced: reason>"` and list it under `Raised`.
- It also loses work, writes a wrong record or ships unseen, and the open item is not yet a hotfix → mark it with `python3 ~/agent-evals/bin/gh_queue.py hotfix <num> "<reason>"` too (the reason must contain `loses work`, `wrong record` or `ships unseen`; state only what the session shows, and mark what is inferred).
- Otherwise skip it as `open match`.

When the `same idea` match of a candidate you queue is closed and the moment came after that fix, name the match's issue number in the body.

Price each candidate you queue, each sighting you record, and only the three costliest skipped waste moments, with one call each, and paste the line it prints unchanged:

`python3 ~/.claude/scripts/tools/moment_price.py price` with `<file> <first>-<last>` for an export file; for a live session `--session <session id> --rows <row numbers> [--file <transcript file>]` or `--call <call ids>`, or, when only a window is known, `--session <session id> --since <first row time> --until <last row time>` (its line carries `(whole window)`). When the script stops, paste `unpriced: <reason>`.

One command for each candidate you queue; a cut passes `--work-evidence`:

```bash
python3 ~/agent-evals/bin/gh_queue.py new "<title, no backticks or $>" --origin hillclimb --kind <chore|method|live-edit> --direction <convergent|accretive> --source <repo-relative path the fix touches, such as claude/.claude/scripts/review/x.py> [--work-evidence "<data-ingest file>: <row count>"] --body - <<'EOF'
<one sentence naming the gain>
Session cost: <price line or unpriced: reason>
Session count: <N>
## Context
<the moment and what it cost>
## Done when
<a command or a file read that shows the result; name a test only for a bug that loses work, writes a wrong record or result, crashes or ships a defect unseen>
EOF
```

On the work machine, write only the toolkit part, in a sighting too: no work code, paths, ticket text or tool output.

## Report

Copy the lines that scripts print unchanged. With no steering lines, N short of M or `check` at exit 1, the report says it is incomplete, names each unread transcript and queues nothing. In this order:

1. The first line of `check`; when the run was cut off, `cutoff <the time>`, the `--until` you passed or the time `list` printed for the current session; the first line of `steering`; one line for each marked file, with what you saved for it, or `none`; the line of `python3 ~/.claude/scripts/tools/moment_price.py run-cost <run>`.
2. The waste check: the moments file's path, then one line for each waste kind of `reader-brief.md` and each other kind the `kinds` line of `check` names but `defect` and `collapse`: the kind, its count there, and up to three moments with file, row and quote, or `none`. Harness rows get one line with their count. Each moment of a correction also names the steering line that failed, or `no steering line`.
3. The `Collapse` section.
4. The log.

`Collapse`: one line for each file of the `collapse` moments, with its `fix_commits` from the scoreboard and the open collapse item `gh_queue.py prior "Collapse <file name>"` names, or the number of the one you queue with `python3 ~/agent-evals/bin/gh_queue.py new "Collapse <file name>" --origin hillclimb --kind method --direction convergent --source <repo-relative path> --body "<fix count> fix commits in 90 days; this run touched it at <file, row>."`. With no `collapse` moment, write `Collapse: none touched`; for each null list of `collapse_candidates`, write `Collapse: unknown, scoreboard could not read <repo>`. A `collapse` moment stays out of the log.

The log:

- `Queued`: waste first, then work defects, then the rest, each part by the `tokens` total of the price line, largest first and `unpriced` last. Each line: title, its row in the table above, the moment (file, row and quote), its price line, the issue number. An environment finding has the price line `unpriced: no moment`.
- `Raised`: the number of each open issue you marked or recorded a sighting on; leave the list out when there is none.
- `Skipped`: one line of counts by reason, such as `fleet-only 3, one repo 1, one-time slip 2, open match 1`. Then one line for each skipped defect in the work (file, row, quote and reason), and one for each of the three costliest skipped waste moments (moment, reason, open match number if any, price line).
- `Project repo`: each fix that lands only there: title, the moment (file, row and quote), the file it would change.
