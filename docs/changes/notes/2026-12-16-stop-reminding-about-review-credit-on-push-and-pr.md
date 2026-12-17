---
type: "Change"
change_type: "fixed"
title: "Stop reminding about review credit on push and PR creation"
description: "Remove only the user-facing review-credit advisory from push and PR creation."
generated: {"by": "claude-code/gpt-6.3-astra", "at": "2026-12-16T23:02:05-06:00"}
seq: 6
origin: "user"
asked: "2026-12-17: The user ruled that close-branch runs one full review and then reports done, reviews later corrections as addenda, never nags about credit on push or PR creation, follows the plan ADR: yes|no decision and always deletes the plan folder."
kind: "fix"
components: ["script/push-branch", "script/git-discipline-gate"]
evidence: ["procedure run"]
watches: []
proof: ["Draft linked-worktree run /tmp/close772-proof.log: push preview and push and PR hook events passed with both missing and stale credit, without a reminder. Scoped git-discipline and push tests cover the surviving guards."]
queue: "772"
---

## Change

Removed the following ranges from base commit `58792499b08d4c6e6307d0043f8c3f9b64096f26`: rule 8 at `claude/.claude/scripts/gates/git_discipline_gate.py` lines 30–36, advisory imports at 95–101 (kept the rule 7 refspec import), dispatch and fail-open wrapper at 489–499, and only the advisory emission at 622–624; the advisory helper in `claude/.claude/scripts/lib/git_push_checks.py` lines 2–3, 6, 10–169; and advisory output and lookup in `claude/.claude/scripts/tools/push_branch.py` lines 87–127 and 232–233. Ref-spec expansion is unchanged.

Removed the stale push reminder from `claude/.claude/skills/review-run/SKILL.md` and `claude/.claude/skills/review-findings/SKILL.md`. `README.md` distinguishes publishing from the lane landing credit check.

## Evidence

Draft linked-worktree run /tmp/close772-proof.log: push preview and push and PR hook events passed with both missing and stale credit, without a reminder. Scoped git-discipline and push tests cover the surviving guards.

Round-one scoped publishing-hook tests passed. A procedure read of the `review-run` and `review-findings` stop contracts confirmed that they no longer instruct appending a push reminder; the lane landing gate was not edited.

## Result

Publishing is quiet about review credit. Landing and all unrelated Git rules are unchanged.

## Watch

-

## Back-out

Revert the change with its linked procedures and tests.
