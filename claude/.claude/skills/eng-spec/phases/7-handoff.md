# Phase 7: Handoff

18. **Compare each promise in `00-ticket.md` and `## Intent` with the final plan.**
    Correct `## Summary`. Each change to `## Intent` without the user's dated ruling, or to a ticket line
    without the ruling that `~/.claude/CLAUDE.md` § Ticket Acceptance Criteria asks for, gets its own ⚠ in `03-decisions.md`, even a ticked `show`.

    **One message, one screen** (`~/.claude/display.md`), aiming at 26 lines. In order, omitting empty parts:

    - The saved spec path, then a **read-back** in the owner's words (≤6 lines; no files, phases or code
      terms): first what it is for and each `Read as:` of `## Intent`, then inputs, outputs, rules and effects on
      existing data.
    - **Check these; starting the build accepts them:** at most four `show` lines, plus every other on access, one line each: the
      choice, and what it costs if wrong. Access and personal data come first, then the costliest. Glossary words share one line. One more line names the topics of the rest, in
      `03-decisions.md`.
      Include an inseparable oversized opening even if no other `show`: one acceptance line with size, share and reason, not a question.
    - **Left out:** each problem you found and leave alone, one short line each.
    - **Not reviewed:** each repair after the last review round that changed behavior, and what happens now.
    - Every open ⚠ line, a scope warning first. More than one → one line each: the question, your rec and what it
      costs if wrong, with the blocks in `03-decisions.md`. Else one block each:

      ```
      **Q7. When a person is marked gone** (needs its own yes)
      - Rec: after 2 missed runs.
      - Other options: after 1 missed run; never automatically.
      - Why: it deletes their saved rows. After 1 run, one bad read would delete a current user's.
      ```

      Every real option appears, in a few words. Why is 1–2 sentences: what makes
      it the user's, and what the strongest other option breaks.

      A line on product behavior shows the outcomes on a real example first, and its Rec last:

      ```
      **Q4. No notice for a small price change** (the ticket says every change)
      - One price goes from $1 to $2, another from $400 to $401.
      - Every change: both send one. Only from 5% up: only the first.
      - Rec: from 5% up, because most changes are a few cents.
      ```

      Mark each line or block as `~/.claude/display.md` marks asks, with 🔷 in place of ❓ on a decision (D) heading.
      Changed promises share **one ask**: one numbered `ticket → plan` row each, including those under a scope
      warning. Invite one reply, e.g. “1–4 yes, 5 no”.
      Every plan check that touches an outside account or needs a secret key, the close's too, shares one ⚠ line: which
      account, what the runs create, in which phases, reruns included. Log the yes in those words: `/code` runs on it.
      Never a live or paid account: the user runs those.
    - End on `Reply by number, or say yes to all.` A yes to all never covers a line that needs
      its own yes: mark it as Q7 is marked, and name it beside the yes to all. Offer none when each line needs its own.

    Before you send it, add `Listed under Check these on <date>` to the block and the spec line of each choice and word in **Check these**, topics apart; in a word ruling, after `<who>`.

    No open ⚠ → ask nothing; continue to 18a and send the message at handoff.

    A reporting lane sends this to its orchestrating session (`_shared/lane-brief.md`). That session rules a
    ticket line only where that section lets it, and passes the rest and the lines to check on to the user.

    On the reply, log who ruled and when, tick each line it answers, and update the spec.
    Settle a changed answer or a correction as a `DESIGN GAP`, and re-check what its repair
    touched. Ask again only about a line the reply left open or its repair opened. No commit
    and no handoff while a line is unticked.

18a. **Log the plan.** One row, once:

    ```bash
    ~/.claude/scripts/telemetry/log-spec-run \
      slug=<task dir basename> ticket=<ID|none> verdict=finalized \
      phases=<count> criteria=<count> decisions=<count> \
      research_q=<count> gaps=<count> falsified=<count> \
      plan_review_findings=<count> plan_review_rounds=<count> \
      plan_review_alts=<raised> plan_review_alts_taken=<accepted>
    ```

    - `criteria`: all `Success Criteria` bullets plus all `acceptance-criteria.md` ids.
    - `gaps`: DESIGN GAPs raised and resolved in Phase 6.
    - `falsified`: false claims the sweep repaired.
    - `plan_review_findings`: blockers plus GAPs across all review rounds.

    Dropped after research → log `verdict=abandoned` instead.

    Report failure in one line and continue.

18b. **Stop after planning.** Never ask whether to implement. Never dispatch a coder or invoke `/code` here.

    Run `python3 ~/.claude/scripts/code/plan_check.py check --final <task dir>/spec.md`.
    Exit 1 → fix every row, repeat step 18 for changed promises and rerun the check.

    Unresolved gate → report and stop without commit or handoff.

    Otherwise commit only `<task dir>` on the ticket branch before handoff:
    `git add -- <task dir> && git commit -m "<ticket>: add plan" -- <task dir>`
    (two calls after `EnterWorktree`; no ticket id: `-m "add plan"`). Run neither command, and say why, when:

    - the branch is the trunk;
    - `git status --porcelain -- <task dir>` prints nothing: the folder is ignored or
      unchanged. Never force the add.

    Hand off after a skip. Failed add or commit → report output and stop without handoff.

    Give the saved spec path, each approved `ticket → plan` change and the unsent parts of step 18.

    End with:

    > Plan saved. Name any line above to change, or clear this conversation with
    > `/clear`, then run `/code <task dir>/spec.md`.

    Substitute the absolute path. A line the
    user names is a changed answer: settle it as in step 18, then commit and hand off again,
    with no second row from step 18a.
