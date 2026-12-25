# Phase 5: What the user wants

A conversation about what the feature should be: never a list of questions, never a design to approve.

11. **Open `<task dir>/03-decisions.md` on entry.** Reuse an existing ledger,
    including its IDs, rulings, dependencies and deferrals. Add only missing
    sections and items. If absent, `Write` it from the architect briefs: one
    checklist line per decision or open question, in the order you will settle them.

    ```markdown
    # Design Decisions — <slug>

    > Research: ./02-research.md
    > Status: 0/N resolved

    ## Intent

    ## Queue

    - [ ] D1. <decision point, one line> — from <architect>
    - [ ] Q1. <open question> — from <architect>

    ## Resolved

    ## Direction & Constraints

    <!-- NOT-a-decision context: user constraints, ruled-out directions, corrected ticket premises. -->
    ```

    Items are ADD-ONLY: a decision that surfaces later gets appended to
    the queue, never handled off-ledger.

    Read `<task dir>/prior-work.md` when it exists. Its constraints go under
    `## Direction & Constraints`.

12. **Look for what could change what gets built.** Walk through the finished work as the people who use and run it:
    the next morning, two people at once, a mistake to undo, a service that is down, who may see or keep private
    details. Look each doubt up in the code and the repo's documents. Then settle:

    - **What it is for:** who needs this, and what they cannot do today.
    - **What you found** that changes how the ticket looks: a part that exists, a line that cannot hold, a missing
      piece. Check it again before you send it.
    - **Where it could go:** ways you would really build that differ in what a user can do, a smaller one if it makes
      sense. How to build it, a name, a limit or a test is not a way.
    - **The ask:** one thing only the user knows or wants that tells the ways apart. Work out what each likely answer
      would change. All lead to the same plan → no ask.

12a. **No ask and no Scope warning, or the user told you to decide everything → no conversation.** Write under
    `## Intent`, as yours, what it is for, what you will build and the size. Say it in three lines and go on.

12b. **Open the conversation, then end the turn.** Plain prose, read in a minute, no file names or code terms:

    ```
    You want a waiting list for tools that are lent out. My guess is that members give up when a tool is gone. A loan
    has no end date, so a list could not say how long the wait is.

    **The list, as written:** you get a mail on your turn, whenever that is. The larger one.
    **Loans that end:** the tool's page shows when it is free. Half the work, but nobody can claim the next turn: the
    ticket's line on order goes. I would build this one, because it shortens the wait.

    **Think of the last time someone wanted a tool that was out. What did they do?**
    ```

    - They have forgotten the ticket: every message, the short ones too, first says which product and what the
      ticket adds, and calls an example made up when it is.
    - Found nothing → leave it out. One way left → say what you doubt about it.
    - Each way has its size, what it shuts out and each ticket line it drops. Never number the ways.
    - The ask comes last and alone: open, about a real moment in this product, never a pick between the ways.
    - The paths of an open **Scope warning** are the ways. No other ask → ask if the full scope is worth it.
    - A lane sends each message to its `report-to` session, which asks the user.

12c. **Write the answer down before anything else.** Under `## Intent`: the ask, the user's words with the date, and
    `Read as:` the narrowest reading and what it changes. "Go" is the way you named; a ticket line it drops
    still waits for a yes in Phase 7. Then reply, in half the length:

    - Something new, or a correction → say which way falls away, which opens, which ticket line is now wrong.
    - A clash with what they said or the product does → show both in one real case.
    - "Depends" or "confusing" → look up the fact that decides it. A trade-off → one real case, what you would do and
      what that gives up.
    - A pick or a short yes → settled.

    Ask again only when their answer raises an ask that passes step 12. Every other doubt, and each line of the
    queue, waits for Phase 5b.

12d. **End it yourself**, at "go" or when no answer would change what gets built. Close without a question, and save
    it under `## Intent`: what gets built and what not, what it is for, each changed ticket line, the size and the
    costliest part.

    - A changed ticket line the user did not rule on → a ⚠ line.
    - The architect's brief lacks this way → get it with `SendMessage`, and queue its decisions.

## Scope warning

Before step 12, compare the simplest complete design with the ticket's goals. One requirement drives
disproportionate work, or the total is unexpectedly large even within scope → add one ⚠ **Scope warning** decision
to `03-decisions.md`, and update it in place while it is open. Otherwise stay quiet. After a ruling, only new
evidence that materially changes the trade-off opens another.

Show the affected areas, their rough size, the main costs and the simpler full-scope design you considered.
Recommend a path and contrast a concrete alternative: what users keep, what they lose, what maintenance it avoids.
Name the smallest path the ticket allows too: what the app can already do, its first phase alone, or waiting for a
missing part. Still open in Phase 7 → ask there whether to proceed or revisit the named requirements.

Keep the original scope and hold the handoff until it is ruled. If the scope changes, revise the decisions, plan
and criteria it touches, and repeat their checks and approvals.
