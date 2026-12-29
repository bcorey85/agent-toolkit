# Shared Fork-Runner Plumbing (`/review`, `/review findings=`)

## Run folder

In a review run, `<repo>` is the repo its `repo=` or `--repo` argument names, on a resume too. With no such argument it is your starting directory's repo. `git -C '<repo>' rev-parse --path-format=absolute --git-path code-phase` prints `<run folder>`. Create it with `mkdir -p` before the first write. Write only the skill's run-folder files, each with the Write tool. When Write is refused, pipe the text into `python3 ~/.claude/scripts/code/write_stop.py <file name> --repo '<repo>'`.

## Moving an earlier run's files aside

Before a new run first writes its state file, run `python3 ~/.claude/scripts/code/write_stop.py --start <file names the skill gives> --repo '<repo>'`. Never run it on a resume that goes on from the saved state.

## Waiting on an Agent

Dispatch every agent in the foreground (omit `run_in_background`): the Agent call returns when the agent ends, with its report, or says the report came as a message from the agent; use that report. When the call returns only an agent id, wait for its completion notice; with no notice and no report yet, run `python3 ~/.claude/scripts/code/code_wait.py agent <agentId>`, again while it prints `Still working`. Make every `code_wait.py` call with the Bash `timeout` set to 600000. Never end the run while a background command or agent you dispatched works, except on a stop or cancel, as `~/.claude/agents/code-fork.md` says.

## Ending the run hands back

Write the final stop text to the skill's stop file with the Write tool. One that overflows a screen: first save it whole under `## Stop` in `<state>`, then cut it as `~/.claude/display.md` § One Screen says, naming that file. Keep whole any `!` line the skill puts in the stop, and a row for each `open` finding, each should-fix left in and each stray; shorten `fixed`, `skipped`, `advisory` and `coverage` first. Your final reply is then only the line `Stop written: <absolute path of the stop file>. Unless the skill you are running says how to read it, read that file and say it word for word.` When you wrote no stop file, the final reply is the stop text itself. A stop states what stopped and what happens next, ends with the skill's `To go on:` line when the skill's rules call for one, never ends on a question, and never calls `AskUserQuestion`.
