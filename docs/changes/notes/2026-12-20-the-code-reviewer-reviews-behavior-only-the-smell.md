---
type: "Change"
change_type: "changed"
title: "The code-reviewer reviews behavior only; the smell-reviewer owns structure, comments, repo rules and unasked files"
description: "The code-reviewer drops its structure step, comment check, written-repo-rule check and unasked-file check, and the smell-reviewer takes all four with its own CLAUDE.md read; the review loop sends the smell-reviewer beside every first code review outside branch-exit, and /peer-review sends it too."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-20T23:40:00-06:00"}
seq: 8
origin: "user"
kind: "user-rule"
components: ["agent/code-reviewer", "agent/smell-reviewer", "agent/review-loop", "skill/peer-review", "script/review-core"]
evidence: ["bench round", "user rule"]
watches: []
test: ""
proof: ["2026-12-20-the-code-reviewer-cut-to-the-shared-core-plus-its"]
asked: "2026-12-20: asked by the user (#871 follow-up)"
overlap: "none: no other open change edits the code- or smell-reviewer duties"
queue: "871"
---

## Change

- `claude/.claude/agents/code-reviewer.md`: owns correctness, security, contracts and query and I/O cost only. Step 3 (Structure), Step 2's written-rule check, its Comments check and its Unasked-files check are cut, with their rubric rows (core:S4, code:S3, smell:S1–S6, smell:N). The ranking line no longer orders structure findings.
- `claude/.claude/agents/smell-reviewer.md`: holds the structure rules itself instead of reading code-reviewer's Step 3 at run time, reads the repo's CLAUDE.md or AGENTS.md first, and runs the written-repo-rule (core:S4), Comments (smell:S6) and Unasked-files (code:S3) checks every round. Narration comments are no longer deferred to the code-reviewer.
- `claude/.claude/skills/_shared/review-loop.md` Step 2 and `claude/.claude/scripts/review/review_core.py` `round_plan`: round 1 sends the smell-reviewer in every scope but `phase` (no reviewers) and `branch-exit` (where `/close-branch` Step 2 already runs it on the whole branch), with no 40-line or new-file gate. The `A smell-reviewer runs this round: skip Step 3.` line is gone.
- `claude/.claude/skills/peer-review/SKILL.md`: dispatches the smell-reviewer beside the code- and docs-reviewers.
- Round 2 now sends the smell-reviewer too, in every scope: the code-reviewer used to run the comment and repo-rule checks every round, so a fix diff keeps them.

## Evidence

#871 (finding 2026-12-20-the-code-reviewer-cut-to-the-shared-core-plus-its): on 41 real-bug trees, the code-reviewer cut to the shared core plus the code duty pack, with no structure pass, comment check or repo-rule check, caught 18 of 37 key bugs against the full agent's 13 and native /code-review's 21, at $0.37 a review against $0.50. User ruling 2026-12-20: ship the bug-only code-reviewer before work. The smell-reviewer's CLAUDE.md read follows #740's kit-C smell pack (100% comment recall there) and #869's miss without it (0/3 on TLDR-2's no-comments rule). This ships the duty move on the live prompts, not #871's exact core text; the #892 bench measures the core and packs.

## Result

Shipped on the user's ruling from #871's bench round; no rule meter ran on the live prompts. Toolkit suite and lint pass.

## Watch

Structure, comment and repo-rule review findings per review run in the work logs, to confirm the smell-reviewer now files what the code-reviewer used to; and code-reviewer must-fix findings per run, to confirm bug catches hold or rise.

## Back-out

Revert this change: restore code-reviewer Step 3 and Step 2's written-rule, Comments and Unasked-files checks with their rubric rows, restore the smell-reviewer's run-time read of code-reviewer Step 3, and restore `SMELL_MIN_ADDED_LINES = 40` and the round-1-only gate in `review_core.round_plan`.
