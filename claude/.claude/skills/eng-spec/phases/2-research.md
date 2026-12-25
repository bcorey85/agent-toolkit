# Phase 2: Goal-blind research (before any design thinking)

5. **Run the goal-blind research script** with the path to
   `00-ticket.md` and the task directory:

   ```bash
   python3 ~/.claude/skills/eng-spec/scripts/goal_blind_research.py \
     --ticket <task-dir>/00-ticket.md --task-dir <task-dir>
   ```

   When Phase 1 read the ticket from a file inside the repo, also pass
   `--source-ticket <repo-relative-path>` so research searches skip it. The script runs
   `spec-questions → spec-leak-check → spec-research` and prints the paths (`01-questions.md`,
   leak check verdict, `02-research.md`). Run it once in the background; read its output at the exit notice.

   **Pass the ticket by path, never inline**, and don't hand-edit `01-questions.md`.

   Exits non-zero with `UNRESOLVED` → a question is entangled with the goal.
   Re-run once. A second `UNRESOLVED` → stop and report it; don't wave it through.

   **The user cancels while research runs** → stop the script, then delete only
   `<task-dir>/01-questions.md` with a plain `rm <path>` (no flags), and tell the user the
   directory is left for them to remove.

6. **Read `02-research.md`.** Log each surprise against the ticket (a wrong
   count, a missing piece, something already built) in `03-decisions.md`: create
   it if needed; Phase 5 appends. Propose nothing yet.
