# Phase 5: What the user wants, then the design

## Open the ledger first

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
    - [ ] D2. <decision point> — from <architect>
    - [ ] Q1. <open question> — from <architect>

    ## Resolved

    ## Direction & Constraints

    <!-- NOT-a-decision context: user constraints, ruled-out directions, corrected ticket premises. -->
    ```

    Items are ADD-ONLY: a decision that surfaces later gets appended to
    the queue, never handled off-ledger.

    Read `<task dir>/prior-work.md` when it exists. Its constraints go under
    `## Direction & Constraints`.

## Interview the user

The interview finds out what the user wants. It never asks them to approve your design.

12. **Find what only the user can tell you.** Suppose the work is finished and every ticket line is met to the
    letter. Walk through it as the people who use and run it: an ordinary day, coming back the next morning, two
    people at once, a mistake to undo, a person who leaves, an outside service that is down, the data already
    stored, private details that are sent out or can never be erased. Note each moment where:

    - the result would surprise them;
    - two reasonable people would expect different things;
    - a ticket line cannot hold as written, so it matters what the line is for.

    Look each one up in the ticket, `02-research.md`, the code, and the repo's specs, glossary and decision
    records. Keep it only when they leave it open, it comes up in ordinary use, and you can name two plans that
    both meet every ticket line and build different things. A plan that only adds what nobody asked for, or shows
    the same facts in another place, is not a second plan. How to build it or try it out, a name, a limit, a test
    and an approval are never kept: step 13 settles those.

    With nothing kept and no **Scope warning**, go to step 13. A ticket that spells everything out gets no
    message. Never look for a question to fill one.

12b. **Send one message, then end the turn.** Read § Follow the answer in `~/.claude/skills/interview/SKILL.md`
    before you write it.

    ```
    **Planning overview.** I read the ticket and the code it touches. 11 decisions: 9 follow from them and are
    settled. 2 depend on what you want. 1 surprise.

    **What surprised me**
    The order screen and the returns screen work out a refund differently. The ticket treats them as one.

    **What I'd like to understand**

    ❓ **1. Cancelling after part of it shipped.** Someone orders five lamps. Two ship, and then they press Cancel.
    Today the button is gone once anything ships. What should happen to the two, and to the other three?

    ---

    ❓ **2. Who reads the reason.** They type "found it cheaper". The ticket puts the reason in the mail to the
    supplier. What should the supplier do with it? (Only if they act on it: what about a reason that names a person?)

    Answer however you like. I come back only where an answer leaves two plans open.
    ```

    - Each question is one concrete situation with values this app would show, what happens today or what each
      reading leads to, and an open question. 60 words at most, no file names or code terms.
    - Give no recommendation and no default, and never ask for a yes to your design.
    - Ask at most three, a Scope warning included, the one that changes most of the plan first. Settle the rest in
      step 13, marked `show`.
    - **What surprised me** holds only facts that change what this work can deliver, or what the user must decide
      now. Look each one up again before you send it, and say which part you could not check. Leave it out when
      there is nothing.
    - A **Scope warning** comes first, in its own form and with its recommendation.
    - A lane sends the message to its `report-to` session, which asks the user.
    - The user already told you to decide everything → send nothing. Write your own reading of each question under
      `## Intent`, as yours, and mark the lines it settles `show`.

12c. **Write the answer down before anything else.** Under `## Intent`, one block per question: the situation, the
    answer in the user's words with the date, and `Read as:` the narrowest reading of it, with a case it decides.

    - An answer leaves two plans open → send one more message: the same situation with one detail changed.
    - "You decide", or a question they skip → yours: step 13, marked `show`.
    - Open your next message, whichever it is, with the readings, so the user can correct them.

## Then resolve

### Dependency approval

Apply **Dependency approval** in `~/.claude/CLAUDE.md` even for ticketed or sole options.
For missing approval, open or reuse a ⚠ decision (steps 11–14).
Plan on it, but change no dependency and hold the handoff until ruled. Before ticking, record the user's
specific ruling and source under **Reasoning**.

### Scope warning

Before settling the queue, compare the simplest complete design with the
ticket's goals. If one requirement drives disproportionate work or the total
is unexpectedly large even within scope, add one ⚠ **Scope warning** decision
to `03-decisions.md`. Otherwise stay quiet. Update a pending warning in place;
after a ruling, append a new decision only if new evidence materially changes
the trade-off.

Show the affected areas, rough size where supported, main costs and simpler
full-scope design considered. Recommend a path and contrast a concrete
alternative: what users keep, what they lose and what maintenance it avoids.
Ask the ticket owner whether to proceed or revisit the named requirements: in the interview message when you
know it by then, otherwise in Phase 7.

For a late warning return to steps 11–14. Keep the original scope and block
handoff until explicitly ruled. If scope changes, revise affected decisions, plan and acceptance criteria
with their owners. Repeat affected checks and approvals before proceeding.

### Settle the queue

13. **Settle each line per Who rules in `SKILL.md`, and write it down before the next.**
    A line that `## Intent` answers follows the answer. For any other, first do the reading its
    recommendation needs, so it rests on research, not a guess. Then `Edit` `03-decisions.md`: append the full four-field block
    under `## Resolved`, tick its queue line, bump `Status:`. A ⚠ line gets its
    block too, on your recommendation, but no tick and no bump until the user rules.

    Record each decision as one block headed `### N. [Topic]` with:
    - **Choice:** what was picked.
    - **Reasoning:** why it wins here, and who ruled: you, the user with the date, or `open`.
    - **Alternatives rejected:** each with the user-visible failure mode it would cause.
    - **Trade-off accepted:** what this choice costs.

    - Never batch decisions into a table.
    - No real alternative = constraint: record it under `## Direction & Constraints`.
    - A ruled word is logged as a word ruling (`_shared/plan-format.md`).
    - **Split the check out of the decision.** A claim shaped like _"we know X because we looked at Y"_ is its own queue item.

    Compacted, or unsure what is settled → re-read `02-research.md` and
    `03-decisions.md`. **Never reconstruct a resolved decision from memory, and
    never re-ask one that is already ticked.**

14. No spec until every line without a ⚠ is ticked — the completeness test is mechanical, not "feels finished".
