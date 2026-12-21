---
type: "Change"
change_type: "changed"
title: "Reviewer core and packs ship: code, smell and docs reviewers share one core with one duty pack each"
description: "The code, smell and docs reviewers become one shared reviewer core plus one duty pack each, with #892's three fixes: the smell pack reads CLAUDE.md/AGENTS.md, the code pack traces each copy of changed state, and the core has no restraint essay or leave-it-out rule."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-21T08:20:00-06:00"}
seq: 2
origin: "user"
kind: "user-rule"
components: ["agent/code-reviewer", "agent/smell-reviewer", "agent/docs-reviewer"]
evidence: ["rule meter (#892 tune split, sealed scorer)", "user rule"]
watches: []
test: ""
proof: []
asked: "2026-12-21: asked by the user (ship the reviewer core plus packs with #892's fixes before the workday)"
overlap: "none: test-reviewer v2 (same day) changed the test seat only; this note changes the code, smell and docs seats"
queue: "892"
---

## Change

- `claude/.claude/agents/code-reviewer.md`, `claude/.claude/agents/smell-reviewer.md` and `claude/.claude/agents/docs-reviewer.md` are replaced by #892's kit: #869's arm P v3 shared reviewer core plus one duty pack each (meter 00552341), with #892's three fixes on top. S (meter a7dcf06e): the smell pack reads CLAUDE.md, AGENTS.md and the docs they name before the diff. T (meter a7dcf06e): the code pack's Step 3 opens each copy of state the diff changes. C (meter 756d3715): the shared core drops the restraint essay and the leave-it-out rule, and an out-of-duty finding stays, named for its seat. Models are unchanged (code and smell Opus, docs Haiku). The test-reviewer (v2) and the loop's routing are unchanged.

## Evidence

#892 tune split (registration `proposals/2026-12-20-reviewer-core-code-smell-fixes-892-registration.md`, finding `findings/2026-12-21-892-tune-the-smell-pack-s-claude-md-read-step-and.md`), each arm replayed on #869 P's saved briefs against kit-P. The held-out comparison of S+T+C against the live seats is running and is recorded on #892. User ruling 2026-12-21: ship now.

## Result

Rule meter, tune split, 15 replays per arm, each fix on (new text) against kit-P off: S, comment item caught in 6 of 6 reps on and 0 of 6 off, smell should+ catches 11 on against 4 off. T, KO-01 caught in 3 of 3 reps on and 2 of 3 off. C, code and smell catches 14 on against 12 off, with 0 false alarms in both arms. Held-out against the live seats is not yet in.

## Watch

Must-fix catches and escapes per credited branch, and review rounds per branch, in the work logs, against the weeks before.

## Back-out

Revert this change to restore the separate code, smell and docs reviewer prompts of v1.11.0.
