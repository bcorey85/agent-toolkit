# Phase 5: What the user wants

A conversation about what the feature should be: never a list of questions, never a design to approve.

11. **Open `<task dir>/03-decisions.md` on entry.** Fill gaps only. If absent, `Write` it from the architect briefs: one
    checklist line per decision or open question, in settling order.

    ```markdown
    # Design Decisions — <slug>

    - **Where:** <ticket>, decisions
    - **Status:** 0/N resolved

    ## Intent

    ## Queue

    - [ ] D1. <decision point, one line> — from <architect>
    - [ ] Q1. <open question> — from <architect>

    ## Resolved

    ## Direction & Constraints

    <!-- NOT-a-decision context: constraints (the user's: `user <date>`), ruled-out directions, corrected ticket premises. -->
    ```

    ADD-ONLY: append later decisions to the queue.

    Put any `<task dir>/prior-work.md` constraints under `## Direction & Constraints`.

12. **Look for what could change what gets built.** Walk through the finished work as the people who use and run it:
    the next morning, two people at once, a mistake to undo, a service that is down, who may see or keep private
    details. Look each doubt up. Settle:

    - **What you found** that changes how the ticket looks. Check it again before you send it.
    - **The areas** where two sensible owners of this product would want different things. For each: what you would do,
      and the guess about the people or the business it rests on. A name, a limit or a test is no area.

    Each turn, follow the ticket's examples through your proposal.
    Beside your first proposal for each area, put the fact most likely to change a yes, if any, even if said earlier.
    Look for dead ends and safeguards already in use. Replace words, don't add them.

12a. **How open is the ticket?**

    - **No such area** and no Scope warning, or a yes to all (Who rules) → no conversation. A bug label
      never decides it.
      Write under `## Intent`, as yours, what it is for, what you will build and the size. Say it in three lines and
      go on.
    - **One area** → start at step 12c.
    - **An idea: nobody knows yet what to build** → the first area is who has the problem. Ask about the last time it
      really happened, never what they would want. Expect more turns, and offer a small first piece.

12b. **Lay out the areas, then end the turn.** Three to six, the one most of the plan rests on first:

    ```
    The tool library ticket adds a waiting list for borrowed tools.

    1. **What people want:** I think it's a return date, not a place in line. Loans have no due date today.
    2. **No reply:** I'd offer the tool to the next member after two days.
    3. **Privacy:** I'd show only your place, never names.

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
    - Never ask what the product should do, in a real or made-up case: propose. Only `/interview` asks first.
    - Never list options. Name another design only when an answer makes you want it.
    - Next turn: what their answer tells you, how the design changes, then the harder case it raises, with what you
      would do. None → the next area.

    The first message says which product it is and what the ticket adds; a later one only after a long gap. No
    message has file names or code terms, or promises something to approve: starting the build accepts the plan. Say
    what still runs only when the user must wait for it or act. Call a made-up example made up. A reporting lane sends each
    to its orchestrating session.

12d. **Write each answer down first.** Under `## Intent`, dated, attributed: the user's words, or a relayed answer
    as `phase_rulings.py` lists it, and `Read as:` the narrowest reading and what it changes. Look up what it touches.

    No picked area left, "go" or a yes to all → end it without a question. Say what gets built and
    what not; save that, its purpose, the size and the costliest part.

    - Theirs per Who rules, and no answer ruled it → a ⚠ line for Phase 7.
    - The architect's brief lacks this design → read the code yourself and queue its decisions.
    - Every small doubt, and each queue line, waits for Phase 5b.

## Scope warning

Before step 12, compare the simplest complete design with the ticket's goals and estimate its size: a range of
changed feature code lines, without tests, docs, config or generated files. One requirement drives
disproportionate work, or the range reaches 2,000 and parts can ship alone → add one ⚠ **Scope warning** decision
to `03-decisions.md`, updated in place. After a ruling, only evidence that changes the trade-off opens another.

Show the size, main costs and what users keep and lose against a concrete alternative: pull requests that each work
if the next never comes (plan the first), or the smallest path the ticket allows, such as what the app can
already do.

Hold the handoff until ruled. If the scope changes, revise the decisions, plan and criteria it touches, and
repeat their checks and approvals.
