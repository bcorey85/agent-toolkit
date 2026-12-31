# Phase 5a: The breakdown page

12e. **Send the `architect` one `SendMessage`:** write `<task dir>/breakdown.md` per architect-core § Breakdown page,
    from `03-decisions.md` (path only; its `## Intent` binds the page).

12f. **Open it:** `python3 ~/.claude/scripts/tools/open_page.py <task dir>/breakdown.md`; a reporting lane adds its
    orchestrating session's name. Say that it is open, or give the path it prints. End the turn; after "you decide" go
    on: Phase 7 lists the page. The user's answer comes to your own pane, a lane's too.

12g. **On the reply,** change what the user says and every line that this touches, and name those lines. It breaks
    a ticket line → say how, and let them rule. Then write `Ruled by the user on <date>, every row` under the title.
