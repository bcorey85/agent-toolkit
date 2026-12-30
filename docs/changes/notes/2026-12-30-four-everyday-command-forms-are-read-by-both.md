---
type: "Change"
change_type: "fixed"
title: "Four everyday command forms are read by both command gates instead of refused"
description: "Both command gates read an array that starts a command, a semicolon behind a quoted heredoc word, a here-string behind a file redirect and an escaped comparison, and the git gate looks behind systemd-run."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-30T00:15:49-06:00"}
seq: 1
origin: "session-report"
kind: "fix"
components: ["script/bash-safety-gate", "script/git-discipline-gate"]
evidence: ["replay", "fresh readers"]
watches: []
test: "tests/scripts/test_gate_replay.py::GateReplayTest.test_working_tree_meets_every_corpus_label"
queue: "1121"
---

## Change

Four forms that sessions write every day were refused as unreadable. Both command gates now read them, and judge what they read:

- **An array that starts a command**: `cap=(systemd-run --user --scope …); "${cap[@]}" python3 tests/run.py`. When the command assigns the array once, in plain words, its words take the place of `"${cap[@]}"` (`arrays_written_out` in `lib/bash_known_values.py`). Only the quoted use is read. An array that is added to, set by index, assigned in a loop or used before its assignment stays refused. So does every array in a command that defines a function or runs a program outside `PROGRAMS_THAT_SET_NOTHING`: many shell builtins can change the array under a name the text does not show.
- **A `;` behind the word of a quoted heredoc**: `verify-log --rows - <<'JSON'; echo "exit $?"`.
- **A here-string behind a file redirect**: `cat > note.txt <<< x; echo ok`, when the text is plain or quoted and ends the command.
- **An escaped comparison**: `[ "$day" \< 2026-12-20 ]`.

The last three are forms the bash grammar fails on. `lib/bash_ast_forms.py` shows the grammar a form of the same length and meaning, only when it failed on the command as written.

The git gate now also looks behind `systemd-run`. Until now `systemd-run --user --scope git stash` passed it, so an array with the memory cap would have hidden a git command.

No rule was changed.

## Evidence

The list in #1121 was held against 926,672 different logged commands. Of its forms, normal sessions wrote these and were refused. For the rest no logged command outside the work on the gates was wrongly refused or got a denied command through.

## Result

6,390 logged commands hold one of these forms. Both gates, before and after:

| | Auto mode | Other modes |
|---|---|---|
| Newly passed, all unreadable before | 155 | 147 |
| Newly refused | 0 | 0 |

`git stash` was then planted in each of the 155, in 412 places: at the start, at the end, behind the form and behind the array. All 412 were refused.

A fresh reader tried three times to get a denied command through. The first two reads found four ways: words behind the text of a here-string, an array changed under a disguised name, an operator inside that text, and an unquoted array split by `IFS`. Each is closed. The third read found none, also not in 12,000 generated commands.

## Watch

- `cat <<EOF; ls` with a bare closing word is still refused as unreadable. Quote the word, or put `ls` on its own line.
- An array whose words hold a variable (`(env CACHE=$S/cache)`) or a quote is still refused at the start of a command. So is one beside `export`, `read`, `printf`, `source` or `set`.

## Back-out

Revert the commit. The four forms are refused again, and `systemd-run … git stash` passes the git gate again.
