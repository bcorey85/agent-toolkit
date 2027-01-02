# Phase 6b: Fresh-eyes plan review

When findings or repairs expose new costs or dependency changes, apply
**Scope warning** (`5-interview.md`) and **Dependency approval** (`5b-decisions.md`) before
the next ruling, save, re-dispatch or finalization.

19. **Dispatch `plan-reviewer` with paths only**: the saved `spec.md`,
    `00-ticket.md`, and `breakdown.md` and `acceptance-criteria.md` if there. Never
    the decision log, research, or a conversation summary. First run
    `python3 ~/.claude/scripts/code/spec_surfaces.py parity <task dir>`: each printed line is a GAP.

19b. **Shard above 400 lines.**

    - Run `python3 ~/.claude/scripts/tools/plan_review_shards.py cut <task dir>/spec.md`
      and send one parallel dispatch per path it prints, in place of `spec.md`.
    - Two paths are shards A and B in a temp folder; never write one into the
      task directory.
    - A non-zero exit names a plan defect: fix the plan and run it again.
    - Right after each hand-back, Write it whole to
      `review-round<n>-shard-<x>.md` in the task directory (`a` if unsharded).
    - Before round 2 run `python3 ~/.claude/scripts/tools/plan_review_reports.py check <task dir> 2`;
      stop if it fails.
    - Both shard hand-backs written → run
      `python3 ~/.claude/scripts/tools/plan_review_shards.py clean <the folder holding them>`.

19c. **Round 1 gets a second reader.** In its `plan-reviewer`
message also send one `general-purpose` agent this, with the whole `spec.md`,
never a shard:

    ```
    Your whole job: ~/.claude/skills/eng-spec/templates/dead-code-and-copies.md
    In <task dir>: spec.md, 00-ticket.md, and if there acceptance-criteria.md and breakdown.md, approved by the user.
    ```

    Write its hand-back whole to `review-round1-dead-code-and-copies.md` there.

    Dedup all reports by (section, claim) before step 20. A finding only one
    raised still counts.

20. **Review rounds: STANDARD max 1, DEEP max 2.** Round 1 is a NEW dispatch,
never a `SendMessage` continuation. A DEEP round 2 is a NEW dispatch carrying
the prior findings plus the repair diff: it verifies the diff and what it touches.

    - Only blocker and GAP re-dispatch.
    - `VERDICT: CLEAN` from every reader ends the loop; an ALT alone is clean.
    - After the last round, settle outstanding blocker/GAP items too. The handoff names them.

    `BLOCKER` and `GAP` resolve like a `DESIGN GAP`: settle each per step 13, then edit the plan per step 15. `NIT` is yours to fix or drop.

    **`ALT`:** settle it per step 13. Accepted or declined, its decision block keeps the reviewer's three parts intact.

    A finding ruled out of scope is resolved: log it.

    Persist the revised plan in `spec.md` before re-checking or handing off.
    Before re-dispatching, re-check every count and citation the repair touched.

20b. **Log each round.** One run row, all readers together:
    `~/.claude/skills/review/log-review-finding kind=run lane=eng-spec scope=standalone iter=<round> gate=plan-reviewer n_findings=<n> "result=<PASS|PASS WITH WARNINGS|NEEDS CHANGES>"`

    One finding row per blocker and GAP, never an `ALT`; `actioned` is `fixed`, `deferred` (open) or `skipped_fp` (ruled out):

    ```bash
    ~/.claude/skills/review/log-review-finding kind=finding lane=eng-spec scope=standalone iter=<round> gate=plan-reviewer disposition=fix class=<correctness|test-gap|security|perf|duplication|other> 'file=unlocated' actioned=<fixed|deferred|skipped_fp> level=<must-fix|should-fix|nit> desc=- <<'DESC'
    <finding title, as written>

    <finding body, never a summary>
    DESC
    ```

Continue to Phase 7 (`7-handoff.md`).
