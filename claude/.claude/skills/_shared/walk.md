# The walk

Follow the change from user, request or timer to what it stores and shows. Choose 3–6 stops for a phase, 5–8 for close. Include costly decisions about access, money, data, timing and races.

Each stop covers `path:from-to` (≤40 lines). In ≤25 plain words explain what happens, including the prior behavior if replaced. Give reasons only from code, ticket or plan. Read callees and check counterexamples before claiming a rule holds without exceptions. Check and fix suspected faults; unresolved ones lead `Still uncertain:` or the close findings, not the walk.

Add the walk last from the checkout root: at a phase after checks, diff read, tick and size count, at a close after credit:

```
python3 ~/.claude/scripts/code/review_notes.py add --note 'text' path:from-to --note 'text' path:from-to
```

- Supply all stops once, in reading order. Use `--hunk` instead of `--note` for deletions, forbidden comments and unsafe positions (directives, literals, JSX or template markup). On error stop and resolve it; never layer walks. Anchor above a function's own comment, never between the two, and do not repeat that comment.
- The script inserts up to three comment lines per stop, each marked `NOTE: Review <number>`. Returned `line` and `end` are the shifted code range; the note starts at `line - lines`. For every other `path:line` in the stop, add `lines` for each same-file insertion whose original `line - shift` is at or before it. Check against the displayed tree.
- Post only rows with `lines: 0` (including JSON) via `hunk-notes` (with `--base <base>` at a close), using the returned ranges and original numbers. Check deleted lines on the old side, without new-side shifts.
- `clear-review-notes` removes the recorded blocks, not adjacent comments. A conflict holds work: show it, preserve the person's changes and resolve before retrying. Inspect `edited: true`, including formatter edits, and repeat affected checks. Never restore a whole file or rewrite a user's commit.

**Close:** the notes are no part of `reviewed_tree`. List each stop's `path:line` and title, then paths without a stop.

**Hunk:** one call, `hunk-notes --note "text without backticks or $" path:from-to --note ...` (base first for close). Put each `not posted:` stop, or all on failure, in full in `stop.md` or the close report and name that file in the reply. Don't repeat posted text.
