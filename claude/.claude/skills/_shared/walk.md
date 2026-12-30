# The walk

Follow the change from user, request or timer to what it stores and shows. Choose 3–6 stops for a phase, 5–8 for close. Include costly decisions about access, money, data, timing and races.

Each stop has a short title and covers `path:from-to` (≤40 lines). In ≤25 plain words explain what happens, including the prior behavior if replaced. Give reasons only from code, ticket or plan. Read callees and check counterexamples before claiming a rule holds without exceptions. Check and fix suspected faults; unresolved ones lead `Still uncertain:` or the close findings, not the walk.

Post the walk last from the checkout root: at a phase after checks, diff read, tick and size count, at a close after credit. Make one call with every stop in reading order:

```
hunk-notes --note "text without backticks or $" path:from-to --note "text" path:from-to
```

- A stop on deleted code anchors on the nearest new-side line that hunk shows and says what was removed.
- At a close with every change staged or committed, start the call with `--base <base>`: the plain diff is empty.
- List each stop's `path:line` and title, then paths without a stop, in `stop.md` for a phase, in the close report for a close: a restarted hunk or the next `hunk-notes` call loses the notes.
- Add the note text there for each `not posted:` stop, or for all when the call fails, and name that file in the reply. Don't repeat posted text.
- The walk row of the reply says how many notes are in hunk, where to start, and how many stops stand only in that file.
