---
type: "Change"
change_type: "changed"
title: "Test-reviewer v2 folds test-intent in, runs every branch exit on Opus, and makes culls must-fix"
description: "The test-reviewer becomes one Opus seat that runs the intent audit first, with a per-test cull ledger, then the coverage review; test-intent-reviewer is deleted; /close-branch's review loop sends it at every branch exit with scope: cull; every cull is must-fix."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-21T07:40:00-06:00"}
seq: 1
origin: "user"
kind: "user-rule"
components: ["agent/test-reviewer", "agent/test-intent-reviewer", "skill/close-branch", "agent/review-loop", "skill/test-audit", "script/review-core"]
evidence: ["rule meter (#795 tune split, sealed scorer)", "user rule"]
watches: []
test: ""
proof: []
asked: "2026-12-21: asked by the user (#795: v2 ships today; culls are must-fix)"
overlap: "none: the behavior-only code-reviewer change (PR #101) moved structure and comment duties, not test duties"
queue: "795"
---

## Change

- `claude/.claude/agents/test-reviewer.md`: replaced by the #795 v2 seat (meter commit 978f9d07): one read-only Opus reviewer with the test pack and test-intent's steps. `scope: cull` runs the intent audit first, ending in a per-test ledger whose counts sum to the tests added, then the coverage review. Every audit finding is filed; the tie-break never drops one; a cull held for sign-off is still filed. The missing-test bar is the 2026-11-30 bar the user confirmed on 2026-12-20.
- Culls are must-fix (user rule 2026-12-21): new test:M2 covers `CULL`, `CULL-COVERED`, always-cull shapes and `CULL-MINOR`, filed as `fix` + `[blocker]`; test:S4 keeps only run cost, and test:N no longer holds minor culls. The same change is made in `claude/.claude/skills/_shared/severity-packs/test.md`.
- `claude/.claude/agents/test-intent-reviewer.md` is deleted. `/close-branch` Step 2 sends the smell-reviewer alone; the review loop sends the test-reviewer in every `branch-exit` round 1 (with or without changed tests) with `scope: cull` and the spec and criteria paths, in `review-loop.md` Step 2 and Step 3 and `review_core.round_plan`. `/test-audit` (`claude/.claude/skills/test-audit/SKILL.md`) dispatches the test-reviewer for its cull and cull-all scopes. Files: `claude/.claude/agents/test-reviewer.md`, `claude/.claude/agents/test-intent-reviewer.md` (deleted), `claude/.claude/skills/_shared/severity-packs/test.md`, `claude/.claude/skills/close-branch/SKILL.md`, `claude/.claude/skills/_shared/review-loop.md`, `claude/.claude/skills/test-audit/SKILL.md`, `claude/.claude/agents/smell-reviewer.md` and `claude/.claude/agents/plan-verifier.md` (the test-intent name only), `claude/.claude/scripts/review/review_core.py`, `claude/.claude/scripts/tools/resolve-task-dir.sh` and `README.md`.

## Evidence

#795 tune split (registration `proposals/2026-12-20-merged-test-reviewer-v2-795-registration.md`, commit ceafdeeb): over 9 replays of the test seat on #869's saved briefs, v2 caught 10 should-or-above test key items against the merged v1 seat's 3, with 0 false alarms in both, at $1.31 against $1.00 per replay. Verdict ADVANCE under the sealed rule. The held-out comparison against live's two test seats is still running. User ruling 2026-12-21: ship v2 today, culls are must-fix.

## Result

Rule meter, tune split, 9 replays per arm, new text (v2) against master's merged v1 seat: 10 test catches with v2 against 3 off; key item K3-05 caught in 3 of 9 replays with v2 and 0 of 9 off; KB-11 in 2 of 9 with v2 and 3 of 9 off; false alarms 0 of 142 v2 findings and 0 of 16 v1 findings. Cost $1.31 against $1.00 per replay. Shipped on the user's ruling after the tune verdict; held-out (v2 against live's test-reviewer plus test-intent-reviewer) reports later and is recorded on #795.

## Watch

Cull findings per branch-exit run and how many are fixed, and test-gap escapes per credited branch, in the work logs.

## Back-out

Revert this change: restore test-reviewer.md and test-intent-reviewer.md, the test:S4/test:N cull grading, /close-branch Step 2's two-reviewer dispatch, and the changed-test-only test-reviewer gate in review-loop.md and review_core.round_plan.
