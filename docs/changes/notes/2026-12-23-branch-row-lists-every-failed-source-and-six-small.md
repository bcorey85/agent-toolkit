---
type: "Change"
change_type: "changed"
title: "Branch row lists every failed source and six small telemetry and adr trims"
description: "The branch row's failed list holds every failed source in recorded order, and the adr resolver reports its real error."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-23T14:58:11-06:00"}
seq: 8
origin: "session-report"
kind: "fix"
components: ["script/log-branch-row", "script/log-agent-usage", "script/log-escape", "script/adr-flow", "script/plan-format", "script/resume-review-gate", "script/fork-write-scope", "agent/smell-reviewer", "skill/hillclimb"]
evidence: ["code read"]
watches: []
test: ""
queue: "1020"
---

## Change

`log_branch_row.py` drops its second list of failure labels, so `failed` cannot silently leave a source out. `log_agent_usage.py` reads one JSON document. `log_escape.py` caches the checkout branch and the seed snapshot with `cached_property`. `adr_flow.py` prints the resolver's own error when it times out or cannot start. `is_ordinary_phase` moved to `lib/plan_format.py`, sharing its read with `phase_is_done`. The `fork_write_scope.py` docstrings name all that clears the resume block.

Two stale prompt lines, no rule added or reworded:

- `claude/.claude/skills/_shared/reviewer/packs/smell.md` and the built `claude/.claude/agents/smell-reviewer.md`: the frontmatter description says the review loop sends the reviewer outside phase reviews, except round 1 of `branch-exit`, as it has since #871.
- `claude/.claude/skills/hillclimb/reader-brief.md` drops its line on a refused quote: `hillclimb_reads.py` prints the next step with each refusal.

## Evidence

code read

## Result

The same rows and exit codes as before, except the order of `failed` and the text of the resolver error.

## Watch

-

## Back-out

Revert this commit.
