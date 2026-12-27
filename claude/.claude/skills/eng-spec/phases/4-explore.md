# Phase 4: Architect exploration

9. **Dispatch the `architect` agent** with the scope (frontend / backend /
   fullstack), the ticket, and **`02-research.md`**:

   > Stage 1: return the exploration brief your architect-core Two-Stage Dispatches
   > section defines, no plan. The research was done without sight of the ticket.
   > Only the ticket's behavior binds, with the names outsiders use and the outside
   > services it asks for. A line that dictates a file, internal name, table, library
   > or design becomes a decision point: `<line> → <behavior behind it>`. Take names
   > from the glossary and the code.

   Mark each `→` line ⚠, unless the choice also meets it as written.

   When `<task dir>/prior-work.md` exists, pass it to the architect too. Put the output of
   `python3 ~/.claude/scripts/code/concentration.py churn` (run at the repo root) first in the prompt.

10. If the architect finds no decision point and no open question, it writes
    `<task dir>/spec.md` at once. Still run Phase 5. When it changes nothing, skip Phase 5b
    and step 15; enter Phase 6 at step 16.
