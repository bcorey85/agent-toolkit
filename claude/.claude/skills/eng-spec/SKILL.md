---
name: eng-spec
description: Spec a feature — goal-blind research, architect exploration, then design decisions recorded as they land, those that are yours asked at the end. Always saves the spec to disk, runs planning checks and fresh-eyes review, then hands off to /code in a cleared conversation. Never implements.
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
3-scope · 4-explore · 5-decisions · 6-finalize · 6b-review · 7-handoff

All agent dispatches are pinned — omit `model`; frontmatter pins it.

## Who rules

The user rules only on these, and only in Phase 7. Mark them ⚠:

- a ticket line dropped, narrowed or reworded, where **Ticket Acceptance Criteria** in `~/.claude/CLAUDE.md` does
  not let you rule;
- work added that the ticket does not imply: a table, an endpoint, another ticket's fix;
- a **Scope warning** (Phase 5);
- access the ticket does not settle: who may see or do something, edge cases included, a credential, an
  account, a cost;
- personal data or credentials sent out, kept for good, or alive after their removal;
- a dependency change;
- a choice that goes against an accepted decision record, or a change to what a repo rule keeps for the user, such
  as a glossary word;
- what no later commit can undo: existing data deleted or rewritten, a name stored for good, something posted
  outside the repo;
- product behavior the ticket leaves open, when you hold your recommendation weakly.

Everything else is yours: take your own recommendation, log it as yours and go on. Plan each ⚠ line on your
recommendation too, but act on none before the user rules.

## Persistence and order

The task directory is the memory. Persist each phase's output before advancing:
`00-ticket.md`, `01-questions.md`, `02-research.md`, `03-decisions.md`, then
`spec.md`. The spec is written before finalization checks and kept current through
review. Never ask for save approval or delete the artifacts at handoff.

Research precedes design. Never reorder the first two phases or let the architect
absorb the goal-blind research step.

## Arguments

$ARGUMENTS
