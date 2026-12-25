# Phase 5: What the user wants

A conversation about what the feature should be: never a list of questions, never a design to approve.

11. **Open `<task dir>/03-decisions.md` on entry.** Reuse an existing ledger,
    and add only missing sections and items. If absent, `Write` it from the architect briefs: one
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

    Items are ADD-ONLY: append a decision that surfaces later to the queue.

    Read `<task dir>/prior-work.md` when it exists. Its constraints go under
    `## Direction & Constraints`.

12. **Look for what could change what gets built.** Walk through the finished work as the people who use and run it:
    the next morning, two people at once, a mistake to undo, a service that is down, who may see or keep private
    details. Look each doubt up. Settle:

    - **What you found** that changes how the ticket looks. Check it again before you send it.
    - **The areas** where two sensible owners of this product would want different things. For each: what you would do,
      and the guess about the people or the business it rests on. A name, a limit or a test is no area.

12a. **How open is the ticket?**

    - **No such area** and no Scope warning, or the user told you to decide everything → no conversation. A bug
      label never decides it.
      Write under `## Intent`, as yours, what it is for, what you will build and the size. Say it in three lines and
      go on.
    - **One area** → start at step 12c.
    - **An idea: nobody knows yet what to build** → the first area is who has the problem. Ask about the last time it
      really happened, never what they would want. Expect more turns, and offer a small first piece.

12b. **Lay out the areas, then end the turn.** Three to six, the one most of the plan rests on first:

    ```
    This is the tool library app. The ticket adds a waiting list for tools that are lent out. A loan has no end date
    today, so a list could not tell anyone how long the wait is.

    1. **What people are waiting for:** I think they want to know when a tool is back, more than a place in line.
    2. **People who do not answer:** I would offer the tool to the next member after two days.
    3. **Who sees the list:** I would show members only their own place, never the names.

    Which of these do you care about? I would start with 1. I settle the rest the way it says here.
    ```

    An area they leave out is settled that way for good, ⚠ points aside: save it as yours under `## Intent`. An
    open **Scope warning** is the first area.

12c. **Talk through the picked areas, one a turn.** At most 120 words, as to a colleague:

    ```
    On the waiting list: I think people give up because they cannot see when a tool is back. I would leave the list
    out and show a return date on each tool. That is a third of the work, and it drops the ticket's line on order.

    It falls apart if members fight over the same few tools. I am guessing they do not.
    ```

    - Say what you think, what you would build and what would prove you wrong, and let them react. Where it
      stops or hands over to a person, say what they can do then and what the product does no more.
    - Never ask what the product should do, in a real case or a made-up one: say what you would do.
    - Never list options. Name another design only when an answer makes you want it.
    - Next turn: what their answer tells you, how the design changes, then the harder case it raises, with what you
      would do. None → the next area.

    The first message says which product it is and what the ticket adds; a later one only after a long gap. No
    message has file names or code terms, or promises something to approve: starting the build accepts the plan. Say
    what still runs only when the user must wait for it or act. Call a made-up example made up. A lane sends each one
    to its `report-to` session, which asks the user.

12d. **Write each answer down before anything else.** Under `## Intent`: the user's words with the date, and `Read as:`
    the narrowest reading and what it changes. Look up what it touches.

    No picked area left, or "go", "you decide", "I don't care" → end it without a question. Say briefly what
    gets built and what not; save that with what it is for, the size and the costliest part.

    - Theirs per Who rules, and no answer named it → a ⚠ line for Phase 7.
    - The architect's brief lacks this design → read the code yourself and queue its decisions.
    - Every small doubt, and each queue line, waits for Phase 5b.

## Scope warning

Before step 12, compare the simplest complete design with the ticket's goals. One requirement drives
disproportionate work, or the total is unexpectedly large even within scope → add one ⚠ **Scope warning** decision
to `03-decisions.md`, and update it in place while it is open. After a ruling, only new
evidence that materially changes the trade-off opens another.

Show the affected areas, their rough size, the main costs and the simpler full-scope design you considered.
Recommend a path and contrast a concrete alternative: what users keep, what they lose, what maintenance it avoids.
Name the smallest path the ticket allows too: what the app can already do, its first phase alone, or waiting for a
missing part.

Keep the original scope and hold the handoff until it is ruled. If the scope changes, revise the decisions, plan
and criteria it touches, and repeat their checks and approvals.
