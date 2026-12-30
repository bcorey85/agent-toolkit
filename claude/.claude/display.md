# Display

## One Screen

Every message to the user fits one laptop screen: at most 30 lines, blank ones included, and about 200 words. A line holds 80 characters: a longer one wraps and counts as two or more. Reading and answering must need no scrolling.

- Put what needs an answer last, and cut what changes nothing for the user.
- Too much to fit → each part that a skill asks for gets one short line, and the full text goes in a file that the message names. Every ask, failure and uncertain point keeps one row of at most 75 characters: what goes wrong, and for whom. Why and where stand in the file.
- Too many asks to fit → one line each with your recommendation, the costliest first.
- Longer only when the user asks for it.
- A subagent's report to the session that started it has no such limit.

## Asks to the User

When one message puts two or more asks to the user, start each on its own line with ❓ and its number, put ➡ before your recommendation, and put a `---` line between them.

Leave unchanged asks and commands off unrelated replies. An open ask comes back at the next stop, or when the work cannot go on without it.
