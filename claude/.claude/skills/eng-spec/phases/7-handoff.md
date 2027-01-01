# Phase 7: Handoff

18. **Compare each promise in `00-ticket.md`, `## Intent` and `breakdown.md` with the final plan.**
    Correct `## Summary`. Each change to `## Intent` without the user's dated ruling, or to a ticket line
    without the ruling that `~/.claude/CLAUDE.md` § Ticket Acceptance Criteria asks for, gets its own ⚠ in `03-decisions.md`, even a ticked `show`.

    **One short message,** about 100 words with one question. The user comes from other tickets: each line is clear without the
    plan, and its bold start says the point. A few words of detail go right; more goes one level down as a nested list. In order, omitting empty parts:

    ```
    **The plan is ready. One question: does a lost book end the loan?**

    - ➡ **Yes:** the reader can borrow again, the fee stays open
    - **No:** a lost book blocks the reader until someone closes it

    **Decided for you, say so if one is wrong**
    - **Who sees fees:** the reader and the staff, nobody else
    - **Holidays:** count as loan days

    **5 more choices, 2 problems left alone:** fees, reminders, old loans: `prefix j`, then `d`

    **One follow-up ticket text is ready,** same file: 6 lines

    **Not reviewed:** my last 2 fixes

    Reply "yes" or "no". Everything else: `prefix j`, then `s`.
    ```

    - **The question:** every open ⚠ line, a scope warning first, each with every real option and what it brings or costs.
      Mark each line or block as `~/.claude/display.md` marks asks, with 🔷 in place of ❓ on a decision (D) heading.
      Several → the title says how many, and the end invites one reply, e.g. “1–4 yes, 5 no”.
      - Product behavior → the options show the outcomes on a real example.
      - Changed promises share **one ask**: one numbered `ticket → plan` row each, including those under a scope warning.
      - Every plan check that touches an outside account or needs a secret key, the close's too, shares one ⚠ line: which
        account, what the runs create, in which phases, reruns included. Log the yes in those words: `/code` runs on it.
        Never a live or paid account: the user runs those.
      - A line that needs its own yes says so. A yes to all never covers it: name it beside the yes to all.
    - **Decided for you:** at most four `show` lines, the costliest when wrong, plus every one on access or personal data, those
      first. An unruled `breakdown.md` is one line, else only what left it.
      Its glossary words, unruled, count among the four.
    - **More choices:** every other `show` line and each problem you left alone, by topic. The follow-up ticket of Phase 5a gets
      its own line.
    - **Not reviewed:** each repair after the last review round that changed behavior.
    - **The end:** how to reply, and the key; outside herdr the spec's path.

    The rest goes in the files, never in the message: in `## Summary` a **read-back** in the owner's words (what it is for, each
    `Read as:` of `## Intent`, inputs, outputs, rules, effects on existing data); in `03-decisions.md` what each choice costs if
    wrong, why, and each problem you found and leave alone.

    Before you send it, add `Listed under Check these on <date>` to the block and the spec line of each choice and word under
    **Decided for you**, or under the page's title; in a word ruling, after `<who>`.

    No open ⚠ → ask nothing; continue to 18a and send the message at handoff.

    A reporting lane sends this to its orchestrating session (`_shared/lane-brief.md`), which rules a
    ticket line only where that section lets it, and passes the rest and the lines to check on to the user.

    On the reply, log who ruled and when, tick each line it answers, and update the spec and the page.
    Settle a changed answer or a correction as a `DESIGN GAP`, and re-check what its repair
    touched. Ask again only about a line the reply left open or its repair opened. No commit
    and no handoff while a line is unticked.

18a. **Log the plan.** One row, once:

    ```bash
    ~/.claude/scripts/telemetry/log-spec-run \
      slug=<task dir basename> ticket=<ID|none> verdict=finalized \
      phases=<count> criteria=<count> decisions=<count> \
      gaps=<count> falsified=<count> \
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

    Give each approved `ticket → plan` change and the unsent parts of step 18.

    End with:

    > Plan saved. Name any line above to change, or clear this conversation with
    > `/clear`, then run `/code <task dir>/spec.md`.

    Substitute the absolute path. A line the
    user names is a changed answer: settle it as in step 18, then commit and hand off again,
    with no second row from step 18a.
