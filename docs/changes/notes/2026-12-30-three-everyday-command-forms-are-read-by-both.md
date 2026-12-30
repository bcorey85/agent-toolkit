---
type: "Change"
change_type: "fixed"
title: "Three everyday command forms are read by both command gates instead of refused"
description: "Both command gates read a semicolon behind a quoted heredoc word, a here-string behind a file redirect and an escaped comparison, and the git gate looks behind systemd-run."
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

Three forms that sessions write every day were refused as unreadable. Both command gates now read them, and judge what they read:

- **A `;` behind the word of a quoted heredoc**: `verify-log --rows - <<'JSON'; echo "exit $?"`.
- **A here-string behind a file redirect**: `cat > note.txt <<< x; echo ok`, when the text is plain or quoted and ends the command.
- **An escaped comparison**: `[ "$day" \< 2026-12-20 ]`.

The bash grammar fails on all three. `lib/bash_ast_forms.py` shows the grammar a form of the same length and meaning, only when it failed on the command as written.

The git gate now also looks behind `systemd-run`. Until now `systemd-run --user --scope git stash` passed it.

No rule was changed.

## Evidence

The list in #1121 was held against 926,672 different logged commands. Of its forms, normal sessions wrote these and were refused, and also commands that start with an array (see Watch). For the rest no logged command outside the work on the gates was wrongly refused or got a denied command through.

## Result

4,775 logged commands hold one of these forms. Both gates, before and after:

| | Auto mode | Other modes |
|---|---|---|
| Newly passed, all unreadable before | 102 | 94 |
| Newly refused | 0 | 0 |

`git stash` was then planted in each of the 102, in 260 places: at the start, at the end and behind the form. All 260 were refused.

A fresh reader tried three times to get a denied command through. For these forms the first two reads found two ways: words behind the text of a here-string, and an operator inside that text. Both are closed. The third read found none, also not in 12,000 generated commands.

## Watch

- `cat <<EOF; ls` with a bare closing word is still refused as unreadable. Quote the word, or put `ls` on its own line.
- A command that starts with an array (`cap=(timeout 5); "${cap[@]}" ls`) stays refused as unreadable. Write the words out. Reading it was tried and dropped: a shell can change an array under a name the text does not show.

## Back-out

Revert the commit. The three forms are refused again, and `systemd-run … git stash` passes the git gate again.
