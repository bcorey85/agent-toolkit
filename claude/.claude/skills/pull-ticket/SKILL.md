---
name: pull-ticket
description: Pull Jira ticket context for the current branch before coding. Use for "pull the ticket", "get the Jira context", "what does the ticket say" when a branch/ticket key is in play.
allowed-tools: [Bash, Read, Glob, Grep, Skill, mcp__jira__getJiraIssue, mcp__jira__getAccessibleAtlassianResources]
---

# Pull Ticket Context

Fetch the Jira ticket for the current branch before coding.

## Instructions

1. **Resolve plus fetch** per `~/.claude/skills/_shared/jira-ticket.md` (read it) — **required-ticket caller**: no key means ask; no MCP means stop.

2. **Check ticket status**:
   - 'To Do': tell the user work is starting, in one line. 'In Progress': state the status in the presentation and go on. 'In Review' or 'Done': warn, and ask the user to confirm before going on.

3. **Prior work**: Pipe the fetched raw fields into `python3 ~/.claude/skills/escape/scripts/prod_escape.py candidate - --kind <Jira issuetype> --self <ticket key>`.

4. **Size**, from a quick look at the code the ticket touches: a range of feature code lines added plus deleted, without tests, docs, config or generated files, and the biggest unknown. Say when nothing in the repo gives a basis for a number. When the range reaches 2,000, list the parts that could each ship alone, the first to build on top. It is information: go on without waiting for an answer.

5. **Present**: key, summary, status, acceptance criteria plus suggested approach, the size, then the `candidate` lines.

## Design Note

Devs pull from Jira only (Notion is the PM domain). Ticket descriptions carry summary, AC, and a Notion link when needed.

## Arguments

$ARGUMENTS
