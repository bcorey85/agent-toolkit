---
name: eng-spec
description: Spec a feature — goal-blind research, architect exploration, a short interview about what you want, then a design whose decisions are recorded as they land, those that are yours asked at the end. Always saves the spec to disk, runs planning checks and fresh-eyes review, then hands off to /code in a cleared conversation. Never implements.
allowed-tools:
  [
    Bash,
    Read,
    Write,
    Edit,
    Glob,
    Grep,
    Agent,
    SendMessage,
    mcp__jira__getJiraIssue,
    mcp__claude_ai_Atlassian__getJiraIssue,
  ]
---

# Engineering Spec

Planning only. Phase 1 resolves the input; Phase 7 hands the saved plan to the
user for implementation in a cleared conversation.

## Phase dispatch

Read each phase file on entry, not ahead. After compaction, re-read the current
phase before continuing.

`~/.claude/skills/eng-spec/phases/<n>-<name>.md`: 1-ticket · 2-research ·
3-scope · 4-explore · 5-interview · 5b-decisions · 6-finalize · 6b-review · 7-handoff

All agent dispatches are pinned — omit `model`; frontmatter pins it.

## Who rules

**The user says what they want**, before the design, in the Phase 5 interview: what should happen for the people
who use and run the finished work, where the ticket and the code leave it open. An answer binds like a ticket line.

**The user rules on these**, and only in Phase 7. Mark them ⚠:

- a ticket line dropped, narrowed or reworded so that another result passes it, whoever wrote the ticket. An
  interview answer that says so is the ruling;
- work added that the ticket does not imply: a table, an endpoint, another ticket's fix;
- an act only the user can do: an account, a key;
- each with its own yes: a **Scope warning** (Phase 5); a dependency change; existing data deleted or
  rewritten; something posted outside the repo; money spent.

**You rule on these where the interview left them open, and show them.** Mark their queue line `show`; Phase 7
lists them, and they need no reply:

- who may see or do something, edge cases included;
- personal data or credentials sent out, kept for good, or alive after their removal;
- a choice that goes against an accepted decision record;
- a new or changed glossary word;
- a name stored for good;
- product behavior that the ticket leaves open.

Everything else is yours too. Take your own recommendation, log it as yours and go on. Plan each ⚠ line on your
recommendation as well, but act on none before the user rules. Never ask about work you leave out, and open no
issue for it: Phase 7 lists it.

## Persistence and order

The task directory is the memory. Persist each phase's output before advancing:
`00-ticket.md`, `01-questions.md`, `02-research.md`, `03-decisions.md`, then
`spec.md`. The spec is written before finalization checks and kept current through
review. Never ask for save approval or delete the artifacts at handoff.

Research precedes design. Never reorder the first two phases or let the architect
absorb the goal-blind research step.

## Arguments

$ARGUMENTS
