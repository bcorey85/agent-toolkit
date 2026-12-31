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
evidence: ["user rule", "script test"]
watches: []
proof: []
asked: "2026-12-31: today's stop after a phase cannot be read by someone who comes from another ticket; approved on a sample of a real phase, page and reply, and liked most: the title line, what was decided for them, and the language lessons at the end"
unmeasured: "Whether a session keeps to it. No phase has ended with these words."
searched: {"by": "rg over skills, agents, scripts and tests for the old heads, Waiting:, Task: and stop.md", "others": ["skills/_shared/walk.md joined: the list of walk stops leaves the phase stop, only a note that hunk refused stays", "skills/code/page-look.md joined: a row left alone is a line under what was decided, no ask", "skills/close-branch/SKILL.md joined: it seeds its findings from the new heads"]}
queue: "1152"
---

## Change

- **Order of the page:** title with what the user has now, four lines (needs you, tests, size, look here first), open problems, your call, built as you signed, not on your page, decided for you, not proven yet, up to three features of the language in this phase, notes that hunk refused, hook blocks. An empty head goes.
- **The code** of each signed rule and critical piece stands there as short pseudo code. What only moved is one list.
- **Failures, holds and open problems** come first, in the reply too.
- **An ask** is only what the user alone can decide. A log text, a wording, a repeat of a ruling and a row of the look that was left alone go under what was decided. The size is asked once; later growth is a line.
- **The reply** says what is broken or needs the user, what they have now, and what `go` does. Commit subject, risk, hook blocks and size sums leave it. The commit takes the plan's own line as its subject.
- **`Waiting:` and `Task:`** are the last two lines. `waiting-stops` still reads a stop that has them on top, and refuses a mark in the middle of the text.

Files: `claude/.claude/skills/code/SKILL.md`, `claude/.claude/skills/code/page-look.md`, `claude/.claude/skills/_shared/walk.md`, `claude/.claude/skills/close-branch/SKILL.md`.

## Evidence

The user, 2026-12-31, on a real stop and on a sample of the same phase.

## Result

Not run: no phase has ended with these words. `code/SKILL.md` has 2,975 words, as before the change, with both forms longer by the new heads.

## Watch

The next stops: is something asked that was ruled before, and does a problem stand under a soft head?

## Back-out

Revert the commit. A stop written with its mark at the end is then listed as unmarked until it is answered.
