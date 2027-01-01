# The walk

Follow the change from user, request or timer to what it stores and shows. Choose 3–6 stops for a phase, 5–8 for close. Include costly decisions about access, money, data, timing and races.

Each stop has a short title and covers `path:from-to` (≤40 lines). In ≤25 plain words explain what happens, including the prior behavior if replaced. Give reasons only from code, ticket or plan. Read callees and check counterexamples before claiming a rule holds without exceptions. Check and fix suspected faults; unresolved ones lead the stop's OPEN PROBLEMS or the close findings, not the walk.

Post the walk last from the checkout root: at a phase after checks, diff read, tick and size count, at a close after credit. Make one call with every stop in reading order:

```
hunk-notes --note "text without backticks or $" path:from-to --note "text" path:from-to
```

- A stop on deleted code anchors on the nearest new-side line that hunk shows and says what was removed.
- At a close with every change staged or committed, start the call with `--base <base>`: the plain diff is empty.
- Each stop's title is its step under HOW IT WORKS NOW on the page, in the same order. The text of each `not posted:` stop, or of all when the call fails, stands there under **Not in hunk**.
