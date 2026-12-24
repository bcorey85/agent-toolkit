## Phase-Complete Block

When `plan_edit.py tick` warned that changed code has no test, the `No tests ran:` line names each of those files, with the test evidence you hold from another run or the reason no test applies. Never list a file without one of the two.

**B — Stop for sign-off** (any phase but the last):

```
Phase <N> complete. Risk: <the phase's risk tag; high when untagged>. Stopped for your review.

Behavior delta (observable change + its proof, max 3 — no internals, no paths):
- <before → after, user-visible>. See it: <test name / command / UI flow>.

Still uncertain:
- <what you could not settle, or where the quality read left doubt>, <what would settle it>

Material surprises or limits:
- <trigger → who is affected and what happens; evidence and where to look or how to work around it, if known>

Read first (/stage queue, blast-radius order):
  ESCALATE:
  - <path> — <its /stage note>
  READ:
  - <path> — <its /stage note>
  SKIM:
  - <path>
Staged mechanically (<n>) — invariant-verified, skip.

Check yourself (answer each in your head; open the file only for one you cannot):
- <question about this phase's code>? `<path>:<line>`

Left for the close: <each command the plan lists in this phase that you did not run, each test under `Suspected older:`, and each thing no test covers yet>
No tests ran: <each changed code file the phase check named> — <the separate command that tested it and its result, or why no test applies>

Files no phase names:
- <path> — <why it changed>

Plan impacts adopted (no AC changed):
- <deviation line>

AC changes ruled by the session (owner <session|plan>):
- <deviation line>

Plan impacts awaiting sign-off (AC changes, not applied):
- <assumed → found → what changes>

Asks for you:
- <question, its context, your recommendation>

Human-only verification remaining:
- <item>

Next:
  1. Read the queue (the agent notes in the hunk review pane) and run the human-only items.
  2. Stage what you've read, then commit it. `Commit subject: <subject>`.
  3. Say go for Phase <N+1> in this session<, or /clear first and run `/code resume <plan path>`: this context is heavy>.

Changes to Phase <N>: say them here, or run `/code resume <plan path> <your feedback>`.
```

Omit every list and line that is empty, `Next` excepted. Name the next phase's `— gate:` condition when it has one.

**C — Last phase**: use block B with only its "Next" block replaced by:

```
All phases built. Next: read the queue, stage what you've read, then commit it. `Commit subject: <subject>`. Then say go for the close (/close-branch).
```

The subject is the phase's `Commit` line in the plan when it has one, else `<ticket id>: Phase <N>: <phase title>`, with no prefix when there is no ticket id.

Skill-invoke `/stage` to build the "Read first" queue and render every entry in its order. A `/stage` note is the one its Phase 2 defines, without the tier; write one for a deleted READ or ESCALATE file too, since the jump list leaves it out. With no `/stage` in this harness, order the changed files yourself: the riskiest to reverse first, each with what changed and what to check.

Human-only items come from the phase's `#### Manual Verification:` section. You ran the ones tagged `agent-verified` before the tick: put that evidence under the behavior delta.

Use evidence already in hand for surprises and limits in ordinary use, even if intended. Distinguish intended limits from defects and verification gaps from established behavior.

Write two or three check-yourself questions from the diff. Each asks what calls a new function, what happens when a new branch fails, or what state a new write changes, and ends with the `path:line` that answers it. Never answer a question in the block.
