---
type: "Change"
change_type: "fixed"
title: "Check pre-commit in the close check environment"
description: "Check applicable pre-commit runner availability before either close reviewer starts."
generated: {"by": "claude-code/gpt-6.3-astra", "at": "2026-12-16T23:02:08-06:00"}
seq: 9
origin: "user"
asked: "2026-12-17: The user ruled that close-branch runs one full review and then reports done, reviews later corrections as addenda, never nags about credit on push or PR creation, follows the plan ADR: yes|no decision and always deletes the plan folder."
kind: "procedure-rule"
components: ["skill/close-branch", "script/close-state"]
evidence: ["procedure run"]
watches: []
proof: ["Draft linked-worktree run /tmp/close772-proof.log: applicable config with no available runner refused; a working runner in the check PATH passed. The no-change check passed without running hooks.", "Round-one draft /tmp/buro772-round1-walk.log: applicable local and mixed-hook configurations refused without pre-commit; the configured runner on PATH and a Ruff-only fallback both passed.", "Final draft `/tmp/buro772-final-smoke.log` accepted the Ruff-only .git URL and files filter and refused an added non-Ruff hook."]
queue: "772"
---

## Change

In `claude/.claude/skills/close-branch/SKILL.md`, use the repo check environment and the existing pre-commit runner resolver before dispatch. `claude/.claude/scripts/lib/close_state.py` now uses the branch-exit environment without plan overrides and permits the existing read-only Ruff fallback for a Ruff-only config, including `.git` repository URLs and supported one-line `files:` filters. Any other applicable configuration still requires pre-commit. This does not run or replace the actual check.

## Evidence

Draft linked-worktree run /tmp/close772-proof.log: applicable config with no available runner refused; a working runner in the check PATH passed. The no-change check passed without running hooks.

Round-one draft `/tmp/buro772-round1-walk.log`: missing required runner refused; a PATH runner and a Ruff-only fallback each passed; adding a required local hook to the Ruff config refused without the runner. The scoped targeted-check tests also passed.

Final draft smoke `/tmp/buro772-final-smoke.log` passed preflight without pre-commit for a Ruff `.git` URL with `files: ^backend/` and refused the same configuration with another required hook.

## Result

A missing prerequisite stops close before reviewer work; actual check failures still surface in the review loop.

## Watch

-

## Back-out

Revert the change with its linked procedures and tests.
