# Phase 7: Handoff

18. **Ask in one message, when a ⚠ line is open.** In this order:

    - The saved spec path, then a **read-back** of inputs, outputs, rules and effects on
      existing data in the owner's words (≤15 lines; no files, phases or code terms).
    - Every open ⚠ line, a scope warning first, one block each:

      ```
      **Q7. When a person is marked gone** (needs its own yes)
      - Rec: after 2 missed runs.
      - Other options: after 1 missed run; never automatically.
      - Why: it deletes their saved rows. After 1 run, one bad read would delete a current user's.
      ```

      Every real option appears, each in a few words. Why is 1–2 sentences: what makes
      it the user's, in security terms for data or a credential, and what the strongest
      other option would break.

      A line on product behavior shows the outcomes on a real example first, and its Rec last:

      ```
      **Q4. Which price change sends a notice**
      - One price goes from $1 to $2, another from $400 to $410.
      - By percent: only the first sends one. By amount: only the second.
      - Rec: by percent, because $10 is an ordinary step on $400.
      ```

      Mark the blocks as `~/.claude/display.md` marks asks, with 🔷 in place of ❓ on a decision (D) heading and ➡ before `Rec:`.
    - End on `Reply by number, or say yes to all.` A yes to all never covers a dependency
      change, a scope warning or what no later commit can undo. Mark each as Q7 is
      marked, and name those lines beside the yes to all.

    A lane sends the message to its `report-to` session, per `_shared/lane-brief.md`. That
    session may rule a ticket line itself. Every other line needs the user's ruling, passed on.

    On the reply, log who ruled and when, tick each line it answers, and update the spec.
    Settle a changed answer or a correction as a `DESIGN GAP`, and re-check what its repair
    touched. Ask again only about a line the reply left open or its repair opened. No commit
    and no handoff while a line is unticked.

18a. **Log the plan.** One row, once, now that the plan is final:

    ```bash
    ~/.claude/scripts/telemetry/log-spec-run \
      slug=<task dir basename> ticket=<ID|none> verdict=finalized \
      phases=<count> criteria=<count> decisions=<count> \
      research_q=<count> gaps=<count> falsified=<count> \
      plan_review_findings=<count> plan_review_rounds=<count> \
      plan_review_alts=<raised> plan_review_alts_taken=<accepted>
    ```

    Count them, do not estimate:

    - `criteria` is every `Success Criteria` bullet across all phases plus every
      id in `acceptance-criteria.md`.
    - `gaps` is the DESIGN GAP items Phase 6 raised and resolved.
    - `falsified` is how many factual claims its sweep found wrong and repaired.
    - `plan_review_findings` is blocker plus GAP across every round of step 20.
    - `plan_review_alts` and `..._taken` are alternatives raised and accepted.

    Log `verdict=abandoned` instead if the plan is dropped after research.

    Non-blocking: if the script fails, say so in one line and continue.

18b. **Stop after planning.** Keep `<task dir>/spec.md` (`<task dir>` = the task directory phase 1 step 3 opened) and its supporting
    artifacts on disk. Never ask whether to save or implement, never dispatch a
    coder, and never invoke `/code` in this conversation.

    First run `python3 ~/.claude/scripts/code/plan_check.py check --final <task dir>/spec.md`.
    Exit 1 is an unresolved planning gate: fix each row it prints, and run it again.

    Any unresolved planning gate → report what remains and stop with no commit and no
    implementation handoff.

    Otherwise commit only `<task dir>`, on the ticket's branch, before the handoff:
    `git add -- <task dir> && git commit -m "<ticket>: add plan" -- <task dir>`
    (no ticket id: `-m "add plan"`). Run neither command, and say why, when:

    - the branch is the trunk;
    - `git status --porcelain -- <task dir>` prints nothing: the folder is ignored or
      unchanged. Never force the add.

    A skipped commit still gets the handoff. If the add or commit fails, as on a hook
    refusal, report its output and stop with no handoff.

    For the handoff, give the saved spec path, the read-back when step 18 asked nothing, and:

    - **Decisions taken:** one line for each decision you ruled, those a user of the
      product would notice first. Test-only ones share one line.
    - **Not reviewed:** each repair made after the last review round, and what it repairs.

    End with:

    > Plan saved. Name any line above to change, or clear this conversation with
    > `/clear`, then run `/code <task dir>/spec.md`.

    Substitute the actual absolute path. Do not clear the conversation yourself. A line the
    user names is a changed answer: settle it as in step 18, then commit and hand off again,
    with no second row from step 18a.
