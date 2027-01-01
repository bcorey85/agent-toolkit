---
type: "Change"
change_type: "changed"
title: "A phase stop reads like the breakdown page and asks only what the user decides"
description: "The page and the reply open with what is broken or needs the user, then show the signed code, what is not on the page, what was decided for them and what is not proven. A wording or a repeat of a ruling is no ask. The mark that waiting-stops reads stands at the end."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-31T17:20:00-06:00"}
seq: 8
origin: "user"
kind: "user-rule"
components: ["skill/code", "skill/close-branch", "script/waiting-stops"]
evidence: ["user rule", "script test", "procedure run"]
watches: []
proof: ["three runs on one saved phase of a real ticket, 2026-12-31: each time the session that built it, cut at its old stop, read § Phase end again and wrote the page and the reply new; the last, on the words as they are now, took 1.3 minutes and 1.63 dollars, and waiting-stops took its page"]
asked: "2026-12-31: today's stop after a phase cannot be read by someone who comes from another ticket; approved on a sample of a real phase, page and reply, and liked most: the title line, what was decided for them, and the language lessons at the end. Later that day, on the first real page in this form: far too long, open problems in prose, code without colors, and a flat list of what is not proven"
unmeasured: "A phase with a breakdown page beside its plan, a phase that is not done, and a live answer to the reply."
searched: {"by": "rg over skills, agents, scripts and tests for the old heads, Waiting:, Task: and stop.md", "others": ["skills/_shared/walk.md joined: the list of walk stops leaves the phase stop, only a note that hunk refused stays", "skills/code/page-look.md joined: a row left alone stays an ask and is named in the reply", "skills/close-branch/SKILL.md joined: it seeds its findings from the new heads"]}
queue: "1152"
---

## Change

- **Order of the page:** title with what the user has now, four lines (needs you, tests, size, look here first), open problems, your call, built as you signed, not on your page, decided for you, not proven yet, up to three features of the language in this phase, notes that hunk refused, hook blocks and trouble with the toolkit. An empty head goes.
- **Length:** the page has about 400 words, never more than 600; the reply about 100 in at most seven bullets. A point that needs more than a few words of detail gets a nested list.
- **The code** of at most three signed rules or critical pieces stands there. It looks like the real code: its place, its own signature, real names and calls, comments behind the code. `waiting-stops --check` refuses a block of a new stop that names no language, or `text`. What only moved is one list.
- **Open problems:** the title says what a person will notice, with at most three short lines under it. A problem that the change causes and whose fix is known and small is fixed before the tick.
- **Not proven yet** groups every case by what settles it, first what must not ship. How to settle each stands under `# Untested` in `run-notes.txt`, which the close reads.
- **Failures, holds and open problems** come first, in the reply too.
- **An ask** is only what the user alone can decide. A log text, a wording, a repeat of a ruling and a pair left as two go under what was decided. Any other row of the look that was left alone is an ask, which holds no tick. The size is asked once; later growth is a line.
- **The reply** says what is broken or needs the user, what they have now, and what `go` does. Commit subject, risk, hook blocks and size sums leave it. The commit takes the plan's own line as its subject.
- **A phase that is not done** says so in its first line, with what is left and the `/code resume` line, and never offers `go`: that would commit unticked work.
- **`Waiting:` and `Task:`** are the last two lines. `waiting-stops` still reads a stop that has them on top, and refuses a mark in the middle of the text.

Files: `claude/.claude/skills/code/SKILL.md`, `claude/.claude/skills/code/page-look.md`, `claude/.claude/skills/_shared/walk.md`, `claude/.claude/skills/close-branch/SKILL.md`, `claude/.claude/skills/_shared/rules/who-rules.md`.

`close-branch/SKILL.md` and `who-rules.md` change in wording alone: they name the new heads of the stop and of the planning message. No behavior of their own changes, and the run below did not test them. They land on the ruling of the orchestrating session, 2026-12-31.

## Evidence

The user, 2026-12-31, on a real stop and on a sample of the same phase.

## Result

One saved phase, a hard one: 13 open points from it and the phases before, no breakdown page. The session wrote both texts again three times, each time from the old stop. The user marked the first page; the last run has all their marks.

| Words | old stop | first run | length limit | all marks |
|---|---|---|---|---|
| Page | 902 | 1,294 | 571 | 587 |
| Reply | 264 | 173 | 143 | 163 |

- **Held in the last run:** every code block in color, with its place, its own signature and real calls; each open problem as three short lines; every case not proven under what settles it, what must not ship first; seven bullets in the reply; the list with causes in `run-notes.txt`. All unsettled points of the old stop are there.
- **Above the aim:** 587 words where 400 is the aim, under the limit of 600.
- **Not shown:** that a small known fault is fixed before the tick. The session could not change the code in this run.

`code/SKILL.md` has 289 words more than before the change.

## Watch

The next stops: is something asked that was ruled before, and does a problem stand under a soft head?

## Back-out

Revert the commit. A stop written with its mark at the end is then listed as unmarked until it is answered.
