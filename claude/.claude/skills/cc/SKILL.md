---
name: cc
description: Read the inline review comments left from Neovim (`<leader>cc`) and hunk review sessions, answer the questions, hand the change requests to `/review findings=`, then clear them.
disable-model-invocation: true
allowed-tools: [Bash, Read, Glob, Grep, Skill]
---

# Read & Apply Claude Comments

The user's comments come from two readers, Neovim and hunk. Both are explicit user-written requests (highest-priority feedback, not heuristic findings). This skill merges them into ONE queue, drives each to a terminal state, then clears handled ones through their owning reader.

## Modifiers

- `+fast` — per `~/.claude/skills/_shared/modifiers.md` (read it when `+fast` or `+deep` is present); pass through to `/review` unchanged.
- `+show` — read and present the comments, then stop (step 4).

## Instructions

**End the turn only where a step below says stop.** Everywhere else, take the next reversible step that follows from the comments (a hand-off to `/review findings=`, a re-run, a read, an edit in scope) and report it afterward. Never end the turn to ask leave for such a step or only to report progress. Ask only in three cases: `~/.claude/skills/_shared/rules/who-rules.md` leaves the decision to the user, the next step cannot be undone or leaves this machine, or two readings of a comment are both defensible.

1. **Parse modifiers** per **Handling rules** in `~/.claude/skills/_shared/modifiers.md` and strip them from the prompt; hold `+fast` to pass through to `/review` in step 5.

2. **Resolve the repo root.** Run `git rev-parse --show-toplevel`. **If it fails (not inside a git repo)**, tell the user `/cc` must be run from within a git repo (comments are scoped per-repo) and stop. Hold the root for the script calls below.

3. **List in-scope entries from BOTH readers.** Use the bundled scripts for ALL reading — do NOT parse or rewrite `claude-comments.md` or hunk's JSONL by hand:

   ```bash
   bash "${CLAUDE_SKILL_DIR}/claude-comments-consume" list "<repo-root>"
   bash "${CLAUDE_SKILL_DIR}/hunk-comments-consume" list "<repo-root>"
   ```

   Stale entries are counted on stderr — sum for the summary.

   **Tag each entry with its source** (`nvim`/`hunk`) — it routes the resolve. Merge into one queue ordered by `timestamp`.

   - **If the merged list is empty**, tell the user there are no fresh comments for this repo from either reader (mention the stale count if any) and stop. Do not invoke `/review`.

4. **Present the entries and triage each one.** Group by file, show each `path:line` with its comment body and its source, so the user can see what is about to be acted on. **Record every `id` + source now** — step 6's resolve needs the exact list, surviving `/review`'s loop.

   Sort every entry into exactly one bucket. Do this as you present, so the user can correct a misread before any coder is dispatched:

   | Bucket       | Test                                                                | Handled by                         |
   | ------------ | ------------------------------------------------------------------- | ---------------------------------- |
   | **change**   | asks for the code to be different                                   | `/review findings=` (step 5)       |
   | **question** | asks you to explain existing code; a correct answer changes no file | answered in conversation (step 5a) |
   | **skip**     | false positive, intentional, or out of scope                        | nothing; note the reason           |
   | **defer**    | needs `/eng-spec`, or blocked on the user                           | nothing; stays queued              |

   When a comment does both ("why is this a dict — should be a list"), treat it as **change** and answer the question in the same reply. When it is genuinely ambiguous, ask — do not guess, and do not silently upgrade a question into a refactor.

   - **If `+show` was passed**, stop here. Do not answer, do not hand off to `/review`, do not resolve.

   **A violation the user turns down.** When the user's own comment turns down a violation `/reflect` reported, put it in **skip** and record it:

   ```bash
   python3 ~/.claude/scripts/telemetry/reflect_rows.py list --repo "<repo-root>"
   python3 ~/.claude/scripts/telemetry/reflect_rows.py outcome --id <id> declined --repo "<repo-root>"
   ```

   The comment is about a violation when it names its id, or sits at the file and line of exactly one `open` violation in `list`. `outcome` also sends the pattern to the sightings ledger; never send it yourself. A comment you yourself skip as a false positive, intentional or out of scope records nothing: the violation stays open.

   **A violation the user caught.** When a **change** comment is about how the code is written, not a wrong result, check it against `~/agent-evals/ENGINEERING.md` (skip this when the file is missing). When the code breaks a sentence there and `list` shows no violation for it, record it before step 5, with the JSON of step 5 in `~/.claude/skills/reflect/SKILL.md` and no `finding_id`:

   ```bash
   python3 ~/.claude/scripts/telemetry/reflect_rows.py catch --repo "<repo-root>" <<'EOF'
   {"findings": [...]}
   EOF
   ```

   Pass the id it prints as the entry's `reflect_id`. A failed `catch` never holds up the fix: name it in the summary.

5. **Hand off the `change` entries to `/review findings=`.** Skip when the bucket is empty — an all-questions queue never invokes `/review`. Call the Skill tool with skill `review-findings` and `args` that start with `findings=`, then:
   - The `change` entries — each with `path`, `line`, `body`, and its `id`. When a comment names a violation id, or `catch` printed one for it, pass it as `reflect_id`. Never pass a `question` entry to `/review`; a coder handed a question will answer it with a diff.
   - Note these are **user-authored review comments** (explicit requests, not suggestions). Never pass source to `/review` or let it rank work. Mark each `change` entry user-reported, except a new requirement or change of direction.
   - Any `+fast` modifier parsed in step 1.

   Let it run its full pipeline. When it hands back, run `python3 ~/.claude/scripts/code/code_relay.py` in the same directory and do what it prints. When the user replies to its stop, run the stop's `To go on:` line with their reply.

5a. **Answer the `question` entries in conversation and log the concept.** Answer at the depth asked. An answer that sends the user to the docs has not handled the comment. This is the whole handling for those entries; nothing is dispatched and no file changes.

   For every answered `question` entry (and the question half of a hybrid `change`+question), distill the pure language or framework concept — never include work code, file paths, symbol names, or project details — and save it to the private learning log:

   ```bash
   python3 ~/.claude/scripts/tools/learning_log.py add --topic "<topic>" --question "<concept question>" --answer "<short conceptual answer>"
   ```


6. **Resolve handled entries.** Fire when **every entry is terminal** (`change` fixed, `question` answered, `skip` triaged) — even if `/review` still runs, even if it never ran. Never wait on a `/review` handoff.

   Using the ids and sources recorded in step 4, call each script with ONLY its own source's ids:

   ```bash
   bash "${CLAUDE_SKILL_DIR}/claude-comments-consume" resolve "<repo-root>" <nvim-id>...
   bash "${CLAUDE_SKILL_DIR}/hunk-comments-consume" resolve "<repo-root>" <hunk-id>...
   ```

   Skip a call entirely when that source has no ids. Pass the `id` of every entry that was **fixed**, **answered**, or **skipped after triage** (note skip reasons in the summary). Do **NOT** pass ids of **deferred** entries — they stay in the queue for next time.

7. **Summarize** for the user: which comments were fixed, which were answered (and how many were saved to the learning log), which were skipped (with reasons, and the id of any violation left open), which were deferred and why, and the stale-dropped count (if any). State that the resolve happened.
