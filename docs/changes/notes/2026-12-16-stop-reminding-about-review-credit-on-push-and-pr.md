---
type: "Change"
change_type: "fixed"
title: "Stop reminding about review credit on push and PR creation"
description: "Remove only the user-facing review-credit advisory from push and PR creation."
generated: {"by": "claude-code/gpt-6.3-astra", "at": "2026-12-16T23:02:05-06:00"}
seq: 6
origin: "user"
kind: "fix"
components: ["script/push-branch", "script/git-discipline-gate"]
evidence: ["procedure run"]
watches: []
proof: ["Draft linked-worktree run /tmp/close772-proof.log: push preview and push and PR hook events passed with both missing and stale credit, without a reminder. Scoped git-discipline and push tests cover the surviving guards."]
queue: "772"
---

## Change

Deleted rule 8 at `gates/git_discipline_gate.py` HEAD lines 30–36, advisory imports at 95–101 (kept the rule 7 refspec import), its dispatch and fail-open wrapper at 489–499, and only the advisory emission at 622–624. Deleted its helper from `lib/git_push_checks.py` HEAD lines 2–3, 6, 10–169; the refspec-expansion functions beginning at 172 are unchanged. Removed push advisory output and its credit lookup in `tools/push_branch.py` HEAD lines 87–127 and 232–233.

## Evidence

Draft linked-worktree run /tmp/close772-proof.log: push preview and push and PR hook events passed with both missing and stale credit, without a reminder. Scoped git-discipline and push tests cover the surviving guards.

## Result

Publishing is quiet about review credit. Landing and all unrelated Git rules are unchanged.

## Watch

-

## Back-out

Revert the change with its linked procedures and tests.
