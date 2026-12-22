---
type: "Change"
change_type: "fixed"
title: "A /code Close pass can rewrite the ticket's Comments section"
description: "The fork write gate passes a rewrite of only the Comments section of an existing 00-ticket.md."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T11:04:00-06:00"}
seq: 3
origin: "session-report"
kind: "fix"
components: ["skill/code"]
evidence: ["issue #951"]
watches: []
test: "tests/scripts/test_fork_write_scope.py::ForkWriteScopeTest.test_a_ticket_rewrite_passes_only_when_it_changes_the_comments_alone"
asked: "2026-12-22T17:11:40Z: the user approved the write gate passing a rewrite of only the Comments section of an existing 00-ticket.md"
queue: "951"
---

## Change

`fork_write_scope.py` passes a code-fork Write to an existing `00-ticket.md` when the text outside its one `## Comments` section, the criteria read from the file, and the issue sources (the url and labels of each `Source:` line) are all unchanged. Every other write outside the run folder is refused as before.

Limit: a comment that quotes a `Source: <issue url>` line, or that has a line starting with `# ` or `## `, is refused.

## Evidence

issue #951

## Result

The close-branch step that rewrites the ticket's comments runs inside a /code Close pass.

## Watch

-

## Back-out

-
