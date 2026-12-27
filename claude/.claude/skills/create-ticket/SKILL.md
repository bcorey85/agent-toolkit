---
name: create-ticket
description: Create a Jira ticket from intent + codebase scoping. Scopes the work against the real repo and writes a TIGHT description. Use when asked to "spec out a ticket", "make a ticket", "create a ticket".
allowed-tools:
  [
    Bash,
    Read,
    Glob,
    Grep,
    mcp__jira__createJiraIssue,
    mcp__jira__editJiraIssue,
    mcp__jira__getJiraIssue,
    mcp__jira__getJiraProjectIssueTypesMetadata,
    mcp__jira__getAccessibleAtlassianResources,
    mcp__jira__searchJiraIssuesUsingJql,
  ]
---

# Create a Jira Ticket

Turn a request (+ the current repo) into one well-scoped Jira ticket.

## Behavior only, in every section

The ticket says what must be true when the work is done. The plan decides the code.

- **Write what a person or another system can observe.** No files, functions, classes, tables, libraries, internal names or designs.
- **Names outsiders depend on are behavior:** an API field, a command, an outside service the user asks for.
- **The request names code** → write the behavior behind it. If you can't tell what that is, ask.
- **All of the work is on the code itself** (an upgrade, a cleanup) → name that goal once, in the summary. Acceptance says what gets better and what stays the same.

Not "add a `retry_send()` helper" but "a message that failed to go out is sent again".

## Brevity contract

The whole point of this skill. A ticket is a pointer to work, not a design doc.

- **The description fits on one screen.** If it doesn't, cut — don't scroll.
- **Bullets, not paragraphs. One line per bullet.** No multi-sentence bullets, no sub-bullets unless truly needed.
- **Definitions are terse:** name the thing, move on. No tool explanations, no domain teaching.
- **Say each thing once.** Don't repeat a point across Why / Scope / Acceptance.
- **Acceptance bullets are testable:** observable outcomes (command, behavior, dead repro) — "works correctly" doesn't qualify. Can't write the check → the ticket isn't clear; fix the ticket.
- **Why = the motivation in a bullet or two.** If the motivation needs a paragraph, it's a doc, not a ticket.
- **Default sections: just `## Work` and `## Acceptance`.** Add `## Why` only if non-obvious, `## Out of scope` only to head off scope creep, `## Open Questions` whenever the work is gated on an unanswered question (see below).
- **Link, don't transcribe** — reference documents, never paste.

If you catch yourself writing prose to sound thorough in the main body: stop, delete it, move it to Notes or cut it.

### Brevity ≠ deletion — never drop load-bearing specifics

The contract kills _padding_, not _content_. Some things are terse AND essential; they stay in the body, never cut, never buried in Notes:

- **Open questions / blocking dependencies** → `## Open Questions` in the body. Anything awaiting a named owner or gating dependency — action items, not discovery; preserve every one with its owner.
- **Load-bearing examples** → keep in the body. A sample that _pins_ the requirement (input/output, payload) is definition, not verbosity — reproduce faithfully. Skippable illustrations → Notes.
- **Verbatim stakeholder asks** → exact quote + attribution. Never reword or drop (park long ones in Notes). The request you were given is no such ask. A quote that names code stays out: the ticket gets the behavior behind it.

Litmus test before cutting a line: _is this padding, or is it a specific the implementer/reviewer can't reconstruct?_ Padding and code detail go. Other specifics relocate at most — they never disappear.

### The verbosity escape valve: `## Notes`

What happens today, rejected behavior, the long "why" → **`## Notes`** at the **very bottom** under a `---`. The ONE place verbosity is allowed.

- The contract above governs everything **above** the `---`. Notes is below it.
- Omit the section entirely when there's nothing worth logging — don't pad it.
- The reader must be able to grasp the ticket from Work + Acceptance alone, ignoring Notes.

## Steps

If the Jira MCP tools aren't available in this session, say so and stop — offer to draft the ticket text inline for manual filing instead.

### 1. Resolve the target

From the user's input figure out: project key, issue type, and parent (if any).

- **Jira URL/key given** (`https://<site>.atlassian.net/browse/ABC-123` or `ABC-123`) — usually the **parent epic** or context; confirm with getJiraIssue before assuming.
- **Cloud ID:** pass the site hostname (e.g. `<site>.atlassian.net`) straight to the jira tools as `cloudId`. Only if that fails, call `getAccessibleAtlassianResources`.
- **Issue type:** default **Task**. Use `getJiraProjectIssueTypesMetadata` if unsure which types exist. File under an epic via the `parent` field.
- If you'd be **overwriting** an existing ticket's description, stop and confirm — don't clobber.

### 2. Scope against the repo

Explore the codebase (Glob/Grep/Read) for what happens today, how big the work is and what is still open. Research is for _you_ — informs bullets, never lands in the description.

**Size check:** if scoping reveals the work can't plausibly land in a few days, flag it and confirm before filing. Don't refuse; the call is the user's.

### 3. Write it (honor the brevity contract)

- **Summary:** imperative, specific, no ticket-key prefix (Jira adds it).
- **Description:** plain markdown (MCP converts to ADF — never ADF JSON). Tight body + optional `---` + `## Notes`.
- Surface genuine forks/risks as a single line in the body; the supporting detail goes in Notes.
- Before you file, read each line once more: a line that names code goes back to **Behavior only**.

### 4. Create + report

- `createJiraIssue` (set `parent` for epic children).
- Report the new key + URL and a one-line summary of what you filed. Don't paste the whole description back.
- The request named code → one line on what you left for the plan to decide.

## Arguments

$ARGUMENTS
