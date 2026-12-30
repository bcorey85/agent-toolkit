---
name: eng-spec
description: Spec a feature — goal-blind research, architect exploration, a short conversation about what the feature should be, then a design whose decisions are recorded as they land, those that are yours asked at the end. Always saves the spec to disk, runs planning checks and fresh-eyes review, then hands off to /code in a cleared conversation. Never implements.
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
    mcp__jira__getAccessibleAtlassianResources,
    mcp__claude_ai_Atlassian__getJiraIssue,
    mcp__claude_ai_Atlassian__getAccessibleAtlassianResources,
  ]
---

# Engineering Spec

## Phase dispatch

Read each phase file on entry, not ahead. After compaction, re-read the current
phase.

`~/.claude/skills/eng-spec/phases/<n>-<name>.md`: 1-ticket · 2-research ·
3-scope · 4-explore · 5-interview · 5b-decisions · 6-finalize · 6b-review · 7-handoff

Omit `model` on every dispatch: frontmatter pins it.

## Who rules

**The user says what the feature should be**, before the design, in the Phase 5 conversation. An answer binds like a
ticket line.

**The user rules on these**, in Phase 7 or by a Phase 5 answer that names the point; a bare "go" is no ruling. Mark
them ⚠:

- added work that the ticket does without, such as another ticket's fix; never its own table or endpoint;
- an act only the user can do, such as opening an account;
- each with its own yes: a ticket line cut or changed that `~/.claude/CLAUDE.md` § Ticket Acceptance Criteria
  leaves to the user; a **Scope warning** (Phase 5); a dependency change; existing data deleted or rewritten;
  something posted outside the repo; money spent; the build's runs against an outside account or with a secret key.

**"You decide", "you decide the rest" or "I don't care", before or in the talk, is a yes to all**, later lines too,
except those needing their own: tick each on your recommendation, mark it `show`, log the words and date.

**You rule on these where Phase 5 left them open, and show them.** Mark their queue line `show`; Phase 7
lists them, no reply needed:

- who may see or do something, edge cases included;
- personal data or credentials sent out, kept for good, or alive after their removal;
- a choice that goes against an accepted decision record;
- a new or changed glossary word;
- a name stored for good;
- product behavior that the ticket leaves open.

Everything else is yours: log it and go on. Plan each ⚠ line on your recommendation, but act on none before the
user rules. Ask only in Phase 5's talk or Phase 7, never in a progress message. Never ask about work you leave out
or open an issue for it.

## Persistence and order

The task directory is the memory. Persist each phase's output first:
`00-ticket.md`, `01-questions.md`, `02-research.md`, `03-decisions.md`, then
`spec.md`. Never ask for save approval or delete the artifacts at handoff.

Never let the architect absorb the goal-blind research step.

## Arguments

$ARGUMENTS
