---
type: "Change"
change_type: "fixed"
title: "No shell runs text a command feeds it, and heredocs are read as the shell reads them"
description: "In every permission mode the Bash safety gate refuses a shell that would run text the command feeds it, and both gates read a command with several heredocs as the shell does."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-29T20:15:09-06:00"}
seq: 13
origin: "session-report"
kind: "fix"
components: ["script/bash-safety-gate", "script/git-discipline-gate"]
evidence: ["replay", "fresh readers"]
watches: []
test: "tests/scripts/test_gate_replay.py::GateReplayTest.test_working_tree_meets_every_corpus_label"
queue: ["1120", "1118"]
---

## Change

**A shell may not run text that the command feeds it, in every permission mode.** The new rule `shell_runs_its_input` of the Bash safety gate refuses a shell whose script comes from a heredoc, a here-string, a pipe, `<(...)` or stdin. It holds behind a wrapper (`env`, `timeout`, `xargs -a`), in a container (`docker exec -i app bash`), on another host (`ssh host`), in a function, a loop or a substitution, and for `source /dev/stdin`. The message names the way out: run the commands directly, or write the script to a file and run the file.

- It takes the place of `here_string_shell`, which auto mode only logged. The new rule is not handed over to auto mode.
- It does not judge the text. No gate reads that text, so none has to guess.
- A shell with a script file or a `-c` string still takes a heredoc as data, and `bash < deploy.sh` passes like `bash deploy.sh`. A heredoc for any other program stays unread.
- `bash -n` and `bash -o noexec` pass, unless another option turns the check off.
- When a script file's name may turn out empty (`bash $X <<E`), the command is refused.
- The rule is in `lib/bash_safety_shell_rules.py`, how a shell is started in `lib/shell_words.py`, and what a wrapper hands on in `lib/handed_words.py`. The last was cut out of `lib/bash_calls.py`.

**A command with several heredocs is read as the shell reads it.** When a body line started with the closing word (`Ex = 1` for `E`), both gates read a syntax error and refused the command. They now read plain heredocs one by one, also `<<-` and a heredoc that shows another one. When the grammar closes a heredoc on another line than the shell does, or takes an operator for part of its word (`cat <<EOF; ls`), or when a command with a heredoc has CR line ends, the command is refused as unreadable: before, the rest of it could go unjudged.

The two go together: that syntax error was all that stopped a denied command in a heredoc behind another heredoc.

`time NAME=value command` is now read, too.

## Evidence

Every different command in the logs was run through both gates, before and after, in auto mode and in the other modes. Fresh readers tried to break both parts with generated and hand-made commands. Each thing they found went back into the change.

## Result

924,514 different logged commands, both gates:

| | Auto mode | Other modes |
|---|---|---|
| Newly passed, all wrongly unreadable before | 100 | 65 |
| Newly refused, a download, decoded text or a scheduled job run by a shell | 5 | 0 |
| Newly refused, harmless | 17 | 4 |

The 17 harmless ones in auto mode: 11 run part of a file or of `git show` through a shell, 3 put two heredocs on one line (the gates misread these before and skipped commands in them), 2 test the shell and 1 tests an `xargs` option. The 4 in the other modes are 2 of the first kind and 2 of the second.

The last of eleven reads found no dangerous command that was refused before and passes now, and no command hidden behind heredocs in 21,902 generated ones that bash or zsh really ran. It found everyday harmless commands that were refused, such as `cat a.sql | dx psql` where `dx` is a function around `docker compose exec`. Those were fixed, and a check of that fix alone passed on its third round.

## Watch

- A command that runs part of a file through a shell (`sed -n 1,9p x.sh | bash`) is refused. Write the lines to a file and run it.
- Which programs open a shell stands in tables in `lib/bash_safety_shell_rules.py`. A tool outside them passes, as it did before this change.
- A function around `docker exec app "$@"` is judged by the words its callers give. With a capital letter in its name, or a `shift` whose count is computed, it is refused when it is fed.
- Not seen: a script held in a variable (`sh -c "$S"`), a `-c` text built by a substitution for a shell in a container (`docker exec app bash -c "$(cat x)"`), a shell that a container image starts by itself, a tool the rule does not know that opens a shell without naming it, and programs that run lines of their input in a language of their own (`make -f -`, `crontab -`).

## Back-out

Put `here_string_shell` back among the moved rules in `lib/bash_gate_pilot.py`, and take the plain-heredoc reading out of `lib/bash_ast_forms.py` in the same step.
