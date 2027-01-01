---
type: "Change"
change_type: "changed"
title: "The breakdown page shows the stages, one tree of homes, and the code to sign off"
description: "The page opens with the stages and the user's calls, then one tree of every name and its file, then pseudo code for the critical pieces, details last. Signed-off rules bind like a ruling. What agents alone need moves to breakdown-notes.md, and the message that the page is ready carries no ask."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-31T16:33:30-06:00"}
seq: 6
origin: "user"
kind: "user-rule"
components: ["skill/eng-spec", "skill/architect-core", "skill/code", "agent/phase-look-reviewer", "agent/plan-verifier", "script/phase-look", "script/plan-check"]
evidence: ["user rule", "procedure run"]
watches: []
proof: ["one run on a real ticket with a saved draft, 2026-12-31: a session read the section again and wrote the page and its notes new, in 2.1 minutes for 0.64 dollars; every section stands in its order, and each of the 67 lines of the doubles list is placed", "one run on a second real ticket by a fresh session, 2026-12-31: from the ticket, the research and these words to a finished page in 6.4 minutes for 3.06 dollars, the search for closest pieces apart; the page has 1,466 words and every section in its order"]
asked: "2026-12-31: on the first real page the session said that the page is ready and then put three asks and a side effect in the chat, though the asks stood on the page already. Later that day: headlines that say the decision, a head without the commit and with what changes today, database, packages and the riskiest step, and no call that decides nothing. Then, over three whole samples: why and what first, stages early and their details last, a map of where everything lives, and pseudo code for the critical pieces to sign off. Then, marked on the third sample: the bold start of a line says the point itself, and the run is the first code. And only what lies on this ticket's path is fixed with it; the rest is listed and queued"
unmeasured: "Whether the finished code keeps to the page: no plan and no build was made from either."
searched: {"by": "rg over eng-spec, architect-core and lane-brief for the page, its message, its labels and who reads it", "others": ["skills/_shared/lane-brief.md stays: the answer to the page still comes in the lane's own pane", "skills/eng-spec/SKILL.md stays: it says what only the user rules on, and the page is where they do", "skills/code/page-look.md joined: what a phase adds goes on the page as a line of its tree", "agents/plan-reviewer.md stays: it reads names, homes and order, which the page still has"]}
queue: "1152"
---

## Change

- **The order of the page:** a fixed head, why and what, the stages in one line each, the user's calls, one tree of where everything lives, the code to sign off, then the details stage by stage. Before, it was fixes, new things, build steps, calls.
- **Why, and what** says what is so today, what will be, why this way and what is not built, with a short example of what people will see. A reason that the ticket does not give is marked as the session's own reading.
- **The left edge carries the point:** a bullet starts with 2 to 6 bold words that say the thing itself. A detail that needs more than a few words goes one level down. Pick, against, watch, misses and stays apart are gone, since they say nothing until both sides are read. True labels stay: ticket, database, done when, glossary words.
- **The tree** alone carries names and homes: every new or moved name, its file, a short comment, and `# was` with its old place, in `yaml` blocks of about ten lines. More than one old place gives a count there, and the list goes to the notes. No `text` blocks: they show in one color.
- **Code to sign off:** about 10 lines that look like the real code, for each critical piece: its place, its own signature, real names and calls, comments behind the code. `plan_check.py page` refuses a block that names no language, or `text`, before the page is called ready. The whole run comes first, from the command or click to the result. Then a rule that decides a result, stored data and who may change it, a sum people rely on, access, money. Moves, wrappers and screen parts get none; in doubt a piece gets code.
- **Length:** at most 1,500 words. Comments in the code have about six words.
- **What stands twice:** only what this ticket changes, relies on or would copy again gets its one home on the page. Every other line stands at the end in one list, real problems seen on the way first. What the user does not pull in is kept as one ready ticket text in `03-decisions.md`; no session posts it. Look-alikes that should stay get one line with their count; each with its reason is in the notes. A move of older code that needs a migration is a call of its own.
- **What it binds:** a signed-off rule, number, stored field or outcome binds like a ruling, and a change to it goes to the user at the next stop. How a body is written stays free. `code/SKILL.md`, `phase-look-reviewer.md` and `plan-verifier.md` say so.
- **`breakdown-notes.md`**, new, beside the page, one entry a name: closest, used by, not called, files, and the detail left off the page. `plan_check.py` takes a new unit by its name in the tree, with its old place there or its closest piece in the notes; `phase_look.py` hands both files to the reader. A page in the form of v2.27.0 still passes.
- **The head** is a fixed set: ticket, size, waits for you, changes today, database and packages, riskiest, status. The commit is gone: `02-research.md` has it. A side effect that people would notice stands under changes today alone.
- **Your call:** first what only the user can rule, then the choices of shape, last the new glossary words with their meaning. With nothing to decide there is no call.
- **`5a-breakdown.md` 12g:** the message says that the page is ready, where it is and which key opens it. Nothing else.

Files: `claude/.claude/skills/eng-spec/phases/5a-breakdown.md`, `claude/.claude/skills/architect-core/SKILL.md`, `claude/.claude/skills/code/SKILL.md`, `claude/.claude/skills/code/page-look.md`, `claude/.claude/agents/phase-look-reviewer.md`, `claude/.claude/agents/plan-verifier.md`.

## Evidence

The user, 2026-12-31, on the first page of a real ticket and on a whole sample in the new form.

## Result

**The second ticket, a fresh session, the words as they are now.** Page 1,466 words, 279 lines; notes 2,007 words. 3.71 dollars in all, 0.61 of it for the search.

- **Held:** the length, the order, bold starts everywhere, `was in 5 places` with the list in the notes, look-alikes that stay as one line with their count, real problems first at the end, six code pieces of 4 to 10 lines with the whole run first.
- **Checked against the code:** eight claims, all true, one of them a count where the research was one short.
- **Off:** two names of the tree of 27 have no entry in the notes. One of the 41 lines of the doubles list is named nowhere: its copy goes away with the change. Two found problems have no place, on the page or in the notes. A few comments in the code run to ten words.
- **Found by the run:** the session put names that go together under one heading in the notes, and `plan_check.py` refused them. It now reads each name of such a heading, and a tree cut by `##` heads to its end.

**The first ticket.** One run on a real ticket, by a session that had drafted the page before. It wrote the page (336 lines) and the notes (153 lines) new in 2.1 minutes for 0.64 dollars.

- **Held:** the order, the headlines, the bold starts without pick or against, eight code pieces of 4 to 12 lines with the whole run first, and the calls.
- **Doubles:** about 37 names were to be moved on the page before the path rule, 23 with it. The other lines of the list stand at the end, each with its place or why it stays.
- **Off:** the lines of the head and `done when` were not bold. Three names stood in the tree twice. It was long: 2,582 words, 28 lines of them on look-alikes that stay. Two real problems stood only in the notes. The text was mended for each of these afterwards.
- **Found by the run:** `plan_check.py` took a closest piece only at the start of a line, and a name's old place only right after `#`. The session puts both after a `·`. It now reads them there.

## Watch

The next page's message: does it hold an ask?

## Back-out

Revert the commit.
