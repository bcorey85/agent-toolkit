---
type: "Change"
change_type: "added"
title: "The builder logs second versions and a reviewer judges what was left"
description: "The builder logs each second version and second word in one file for the branch. A finished phase's stop is refused while a row is open or a line is missing, and the structure reviewer rules what was left, after its own report."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-29T12:15:56-06:00"}
seq: 8
origin: "user"
kind: "user-rule"
components: ["script/phase-log", "script/waiting-stops", "skill/code", "skill/close-branch", "shared/review-loop"]
evidence: ["user rule", "judgment"]
watches: []
asked: "2026-12-29: the user asked that the builder logs what they found, fixed and left, and why, and that the reviewers check it"
unmeasured: "No build has used the log yet. Its price and its effect on what is left in the code are not known."
queue: "1102"
---

## Change

- New script `scripts/code/phase_log.py`. A row holds every place that must go, the piece that stays, and its end: `done`, or `left` or `above-5` with a reason. `done` is refused while no line of a named place has changed since the row was written.
- `waiting-stops --check` refuses a finished phase while a row is open, or when the stop lacks a line that `phase_log.py check` prints. A stop marked `hold` is not checked. `phase_log.py check --into-stop` writes the lines, at most 160 characters for each row; `check --places` prints the rows in full.
- `/code`: the stop and the reply carry **Second versions** with the whole count. The line "Left as two" is gone.
- The review loop, § Step 4: once the structure reviewer's report is in, it gets the rows that were left and rules each one. The script shows no row before that agent has reported. This covers a plain `/review` and the close. `/review` with `phase=` sends no reviewer, as before.
- The reviewer also logs each second version of its report that the builder had not logged. From then on the count says how many the builder did not see.
- A row the reviewer wants repaired can still be left, but its line then shows the objection.
- The close gives no credit while a row that was left has no ruling, and lists each row that stays.

## Evidence

A user rule. In eight test builds the builders never mentioned 72 of 107 second versions left in the code. The builder's own rows cannot show those; the rows a reviewer adds count the ones that reviewer finds.

## Result

Not measured.

## Watch

Builders that log nothing: the stop then says "0 listed", and nothing checks that they looked. A block that is moved unrepaired, or changed a little, passes as `done`, and an undo after `done` is not seen.

## Back-out

Revert the commit.
