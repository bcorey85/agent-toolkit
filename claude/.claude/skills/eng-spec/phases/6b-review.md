# Phase 6.5: Fresh-eyes plan review

When findings or repairs expose new costs or dependency changes, apply
**Scope warning** (`5-interview.md`) and **Dependency approval** (`5b-decisions.md`) before
the next ruling, save, re-dispatch or finalization.

19. **Dispatch `plan-reviewer` with paths only**: the saved `spec.md`,
    `00-ticket.md`, and `acceptance-criteria.md` when step 17 wrote one. Never
    the ledger, research, or a conversation summary. First run
    `python3 ~/.claude/scripts/code/spec_surfaces.py parity <task dir>`: each printed line is a GAP.

19b. **Shard above 400 lines.**

    - Run `python3 ~/.claude/scripts/tools/plan_review_shards.py cut <task dir>/spec.md`
      and send one parallel dispatch per path it prints, in place of `spec.md`.
    - Two paths are shard A and shard B in a temp folder outside the task
      directory; never write a shard into the task directory.
    - A non-zero exit names a plan defect: fix the plan and run it again.
    - Right after each hand-back, Write it whole to
      `review-round<n>-shard-<x>.md` in the task directory (`a` if unsharded).
    - Before round 2 run `python3 ~/.claude/scripts/tools/plan_review_reports.py check <task dir> 2`;
      stop if it fails.
    - When `cut` printed two paths, once both hand-backs are written run
      `python3 ~/.claude/scripts/tools/plan_review_shards.py clean <the folder holding them>`.
    - Dedup the two reports by (section, claim) before step 20. A finding only
      one shard raised still counts.

19c. **Round 1 gets a second reader, for every plan.** In the same message as
round 1's `plan-reviewer` dispatches, send one `general-purpose` agent this
prompt. It gets the whole `spec.md`, never a shard:

    ```
    Read ~/.claude/skills/eng-spec/templates/dead-code-and-copies.md first: it is your whole job.
    Plan: <task dir>/spec.md
    Ticket: <task dir>/00-ticket.md
    Acceptance criteria: <task dir>/acceptance-criteria.md   [when step 17 wrote one]
    Your final message is the report itself.
    ```

    Write its hand-back whole to `review-round1-dead-code-and-copies.md` in the
    task directory. Dedup its GAPs against the `plan-reviewer`'s before step 20.

20. **Review rounds: STANDARD max 1, DEEP max 2.** Round 1 is a NEW dispatch,
never a `SendMessage` continuation. A DEEP round 2 is a NEW dispatch carrying
the prior findings plus the repair diff — a verification pass scoped to the
diff and what it touches, not a fresh read.

    - Only blocker and GAP re-dispatch.
    - `VERDICT: CLEAN` from every reader (no blocker or GAP — a lone ALT still reads
      CLEAN) ends the loop.
    - After the last round, settle outstanding blocker/GAP items too. The handoff names them.

    **Report the delta after round 1**: findings, and how many the previous
    repair created.

    `BLOCKER` and `GAP` resolve like a `DESIGN GAP`: settled per step 13, then back to the owning architect for revised section text that you write in (step 16) — never a patch of your own design. `NIT` is yours to fix or drop.

    **`ALT`:** settle it per step 13. Accepted or declined, its decision block keeps the reviewer's three parts intact.

    A finding ruled out of scope is resolved — log it, do not re-raise
    it next round.

    Persist the revised plan in `spec.md` before re-checking or handing off.
    Before re-dispatching, re-check every count, `file:line` citation, and
    cross-reference the repair touched.

20b. **Log each round.** One run row, with every reader's findings counted together:
    `~/.claude/skills/review/log-review-finding kind=run lane=eng-spec scope=standalone iter=<round> gate=plan-reviewer n_findings=<n> "result=<PASS|PASS WITH WARNINGS|NEEDS CHANGES>"`

    One finding row per blocker and GAP, never an `ALT`; `actioned` is `fixed`, `deferred` (open) or `skipped_fp` (ruled out):

    ```bash
    ~/.claude/skills/review/log-review-finding kind=finding lane=eng-spec scope=standalone iter=<round> gate=plan-reviewer disposition=fix class=<correctness|test-gap|security|perf|other> 'file=unlocated' actioned=<fixed|deferred|skipped_fp> level=<must-fix|should-fix|nit> desc=- <<'DESC'
    <finding title, as written>

    <finding body, never a summary>
    DESC
    ```

Continue to Phase 7 (`7-handoff.md`).
