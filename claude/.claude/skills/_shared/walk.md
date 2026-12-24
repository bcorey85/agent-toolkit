# The walk

Write a walk through this change for the person who will own it. They read it once, beside the diff.

- 3 to 6 stops for a phase, 5 to 8 for a close, in the order the change runs: start where a user, a request or a timer starts it, and follow it to what it stores and shows.
- Each stop names one place, `path:from-to`, at most 40 lines, and says in two or three plain sentences what happens there. Where it replaces older behavior, say what the
  code did before.
- Give a stop to each decision that would be expensive to get wrong: a rule about data, access, money, time or two things happening at once. Give the reason only when the
  code, the ticket or the plan states it.
- State only what you read, called functions included. Before you write "never", "only", "every" or "always", look for the case that breaks it, and name that case.
- The walk explains, it does not judge or predict. Keep what might go wrong out of it: put a suspected fault in your report, with the test that would show it.
- End with the paths that have no stop, on one line, without describing them.

A suspected fault never goes in a stop: check it and fix it. One you leave goes first under `Still uncertain:` in a phase's stop, or in the findings at a close.

Post the stops in order in one `hunk-notes` call per `~/.claude/skills/_shared/nvim-jump.md`.
