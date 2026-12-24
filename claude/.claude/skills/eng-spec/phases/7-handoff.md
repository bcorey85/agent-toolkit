# Phase 7: Handoff

18. **Stop after planning.** Keep `<task dir>/spec.md` (`<task dir>` = the task directory phase 1 step 3 opened) and its supporting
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

    For the handoff, give the saved spec path and say:

    > Plan saved. Clear this conversation with `/clear`, then run
    > `/code <task dir>/spec.md`.

    Substitute the actual absolute path. Do not clear the conversation yourself.
