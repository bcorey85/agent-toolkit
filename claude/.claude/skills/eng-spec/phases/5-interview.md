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
    details. Look each doubt up. Then settle:

    - **What you found** that changes how the ticket looks: a part that exists or is missing, a line that cannot hold. Check it again before you send it.
    - **The ways it could go:** two or three you would really build, that differ in what they do, what they risk or
      how big they are. A name, a limit or a test is not a way.

12a. **How open is the ticket?**

    - **A fix, or one way worth building** and no Scope warning, or the user told you to decide everything → no
      conversation.
    - **A scoped feature** → steps 12b to 12d, one or two turns.
    - **An idea: nobody knows yet what to build** → the ways are different things to build, and what you found starts
      with who has the problem and what it costs them today. Expect several turns: each answer narrows
      the ways until one is clear enough to plan. Offer a small first piece that teaches the most.

    No conversation: write under `## Intent`, as yours, what it is for, what you will build and the size. Say it in
    three lines and go on.

12b. **Say what you found and the ways, then end the turn.** One screen (`~/.claude/display.md`), no file names or
    code terms:

    ```
    This is the tool library app. The ticket adds a waiting list for tools that are lent out.

    What I found: a loan has no end date, so a list could not say how long the wait is.

    **1. The list, as written.** Members queue up and get a mail on their turn. Risk: the first in line does not answer
    and the tool sits on the shelf. About 15 files.
    **2. Loans that end.** Each loan gets a return date, and the tool's page shows it. Risk: people return late and the
    date is wrong. About 6 files. Nobody can claim the next turn, so the ticket's line on order goes.

    I would build the second: it is smaller and answers "when can I have it".

    Does one of these seem good, or do you have anything to add?
    ```

    - Every message first says which product and what the ticket adds, and calls an example made up when it is.
    - Found: only what changes the choice, at most three, a line each. The rest waits for Phase 7.
    - Each way says what it does, its risk, its rough size and each ticket line it drops.
    - The ask is that last line, word for word. Add no other question.
    - The paths of an open **Scope warning** are the ways.
    - A lane sends each message to its `report-to` session, which asks the user.

12c. **Write the answer down before anything else.** Under `## Intent`: the user's words with the date, and
    `Read as:` the narrowest reading and what it changes.

    - A pick → settled; for an idea, the ways inside it come next. "Go", "you decide" or "I don't care" → the way you named. A ticket line it drops still waits
      for a yes in Phase 7.
    - They add or correct something → look up what it touches, then answer in half the length: what it changes, the
      ways as they are now, the same last line. No way changed → settled.
    - A question or "confusing" → answer it with one real case.

    Every other doubt, and each line of the queue, waits for Phase 5b.

12d. **Once it is settled, end it yourself.** Close without a question, and save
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
