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
proof: ["one run on a saved phase of a real ticket, 2026-12-31: the session that built it, cut at its old stop, read § Phase end again and wrote the page and the reply new in 1.1 minutes for 1.37 dollars; waiting-stops took the page at the first try"]
asked: "2026-12-31: today's stop after a phase cannot be read by someone who comes from another ticket; approved on a sample of a real phase, page and reply, and liked most: the title line, what was decided for them, and the language lessons at the end"
unmeasured: "A phase with a breakdown page beside its plan, a phase that is not done, and a live answer to the reply."
searched: {"by": "rg over skills, agents, scripts and tests for the old heads, Waiting:, Task: and stop.md", "others": ["skills/_shared/walk.md joined: the list of walk stops leaves the phase stop, only a note that hunk refused stays", "skills/code/page-look.md joined: a row left alone stays an ask and is named in the reply", "skills/close-branch/SKILL.md joined: it seeds its findings from the new heads"]}
queue: "1152"
---

## Change

- **Order of the page:** title with what the user has now, four lines (needs you, tests, size, look here first), open problems, your call, built as you signed, not on your page, decided for you, not proven yet, up to three features of the language in this phase, notes that hunk refused, hook blocks. An empty head goes.
- **The code** of each signed rule and critical piece stands there as short pseudo code. What only moved is one list.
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

One saved phase, a hard one: 13 open points from it and the phases before, no breakdown page. The session wrote both texts again without running anything.

| | old | new |
|---|---|---|
| Reply | 264 words | 173 words |
| Page | 902 words | 1,294 words |

- **Held:** the order of the heads, open problems first in both texts, no made-up ask, four pieces as pseudo code of 3 to 10 lines, the three checks by hand with what to expect, three language features, `Waiting:` and `Task:` last. All unsettled points of the old stop are there.
- **Checked against the code:** the size, the places and the four pieces are right.
- **Found by writing it:** a pair left as two and a rule on how times compare, which the old stop had not told.
- **Off:** the page is longer. The code blocks named no language, and the text asks for it now. Some lines of the reply open with a label (`Check, Phase 2:`).

`code/SKILL.md` has about 50 words more than before the change.

## Watch

The next stops: is something asked that was ruled before, and does a problem stand under a soft head?

## Back-out

Revert the commit. A stop written with its mark at the end is then listed as unmarked until it is answered.
