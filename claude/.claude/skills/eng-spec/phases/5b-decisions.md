# Phase 5b: Settle the decisions

## Dependency approval

Apply **Dependency approval** in `~/.claude/CLAUDE.md` even for ticketed or sole options.
For missing approval, open or reuse a ⚠ decision (steps 13–14).
Plan on it, but change no dependency and hold the handoff until ruled. Before ticking, record the user's
specific ruling and source under **Reasoning**.

## Settle the queue

13. **Settle each line per Who rules in `SKILL.md`, and write it down before the next.**
    The conversation gave you the bigger picture so that you can answer the small questions yourself. A line that
    `## Intent` answers follows the answer; tick one it makes moot, and name the answer. For any other, do the reading
    it needs and choose what serves `## Intent` best. Then `Edit` `03-decisions.md`: append the full four-field block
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
