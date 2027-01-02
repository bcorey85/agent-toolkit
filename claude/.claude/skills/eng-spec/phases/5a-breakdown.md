# Phase 5a: The breakdown page

12e. **Send the `architect` one `SendMessage`:** write `<task dir>/breakdown.md` and its notes per architect-core
    § Breakdown page, from `03-decisions.md` (path only; its `## Intent` binds the page).

12f. **Search before you say it is ready.** Send the list that comes back, alone, to a fresh `closest-piece-finder`, and its answer
    to the architect, who finishes the page. `python3 ~/.claude/scripts/code/plan_check.py page <task dir>/breakdown.md`
    prints a line → send it back.

12g. **Say only: the page is ready,** its path, herdr `prefix j`, `b` opens it. No ask, pick or side effect. End the
    turn; after "you decide" write the ticket text of 12h and go on: Phase 7 lists the page. An answer here counts.

12h. **On the reply,** change what the user says and every line that this touches, in `breakdown-notes.md` too, and name those
    lines. It breaks a ticket line → say how, and let them rule. Write the lines of `Also found` that they did not pull in,
    without those that stay as they are, as one ready ticket text under `## Follow-up ticket` in `03-decisions.md`. Post it
    nowhere. Write `Ruled by the user on <date>` under each line they ruled by name, and set the head to
    `- **Status:** approved by the user on <date>`.
