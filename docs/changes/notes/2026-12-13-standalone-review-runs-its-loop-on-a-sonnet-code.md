---
type: "Change"
change_type: "changed"
title: "Standalone review runs its loop on a Sonnet code-fork"
description: "/review resolves its inputs in the main session and runs the review loop in the new review-run skill on a code-fork, relaying the stop as /review findings= already does."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-13T19:55:44-06:00"}
seq: 15
origin: "bench"
kind: "procedure-rule"
components: ["skill/review", "skill/review-run", "agent/code-fork"]
evidence: ["bench", "procedure run"]
watches: []
proof: ["2026-12-13: the loop needs nothing only the main session has: asks already end on a stop file with a To go on: line (the /review findings= shape), credit is reserved for /close-branch outside close, and the code-fork's writes stay in the run folder."]
queue: "603"
---

## Change

New `claude/.claude/skills/review-run/SKILL.md` (`context: fork`, `agent: code-fork`, `model: sonnet`, not user-invocable) runs `_shared/review-loop.md` from the inputs /review passes, writes `review-stop.md`, and resumes asks at Step 6. `claude/.claude/skills/review/SKILL.md` maps its arguments, calls review-run, relays with `code_relay.py`, and sends `/review resume <ruling>` back to review-run. `claude/.claude/agents/code-fork.md`, `skills/_shared/fork-runner.md` and the code-fork caller notes in `scripts/code/code_relay.py`, `scripts/gates/fork_write_scope.py`, `scripts/gates/wait_loop_gate.py` and `scripts/lib/agent_names.py` name the new caller.

## Evidence

Bench: standalone /review ran the whole loop in the Opus main session ($36.24 of $117.29 over 50 runs). `/code` and `/review findings=` already fork into code-fork, the shape an earlier finding settled for cutting main-session cache reads.

## Result

Procedure run only; the five-tree smoke on the queue item measures main and fork cost.

## Watch

-

## Back-out

Restore /review's direct loop run and delete review-run; the loop text is unchanged by this note.
