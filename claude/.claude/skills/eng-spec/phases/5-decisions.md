# Phase 5: Design resolution, logged as it lands

## Open the ledger first


11. **Open `<task dir>/03-decisions.md` on entry.** Reuse an existing ledger,
    including its IDs, rulings, dependencies and deferrals. Add only missing
    sections and items. If absent, `Write` it from the architect briefs: one
    checklist line per decision or open question, in the order you will settle them.

    ```markdown
    # Design Decisions — <slug>

    > Research: ./02-research.md
    > Status: 0/N resolved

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
In Phase 7, ask the ticket owner whether to proceed or revisit the named requirements.

For a late warning return to steps 11–14. Keep the original scope and block
handoff until explicitly ruled. If scope changes, revise affected decisions, plan and acceptance criteria
with their owners. Repeat affected checks and approvals before proceeding.

### Settle the queue

12. **Read `<task dir>/prior-work.md` when it exists.** Constraints go under
    `## Direction & Constraints` _as they land_.

13. **Settle each line per Who rules in `SKILL.md`, and write it down before the next.**
    First do the reading its recommendation needs, so it rests on research, not a
    guess. Then `Edit` `03-decisions.md`: append the full four-field block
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
