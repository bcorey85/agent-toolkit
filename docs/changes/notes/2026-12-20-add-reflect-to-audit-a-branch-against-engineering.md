---
type: "Change"
change_type: "added"
title: "Add /reflect to audit a branch against ENGINEERING.md"
description: "A new user-invoked /reflect skill reads ~/agent-evals/ENGINEERING.md and reports where the current branch's changes break it, with the line, the quoted principle, the cost to a reader and the smallest fix. It edits no file."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-20T23:30:57-06:00"}
seq: 11
origin: "user"
kind: "procedure-rule"
components: ["skill/reflect"]
evidence: ["user request", "procedure run"]
watches: []
proof: ["The /reflect run on 2026-12-20 on an ar-exception-desk branch resolved the merge base with origin/HEAD, read ENGINEERING.md in full, dropped candidates a plan decision settled, and reported two findings with path:line, the quoted principle, the reader cost and a fix, then listed the skipped sections."]
asked: "2026-12-20: the user asked for a slash command that checks the current branch for violations of the engineering philosophy document, to use at home and at work"
unmeasured: "A user-invoked report with no work-log metric; its findings feed /review findings= by hand"
---

## Change

- `claude/.claude/skills/reflect/SKILL.md`: new skill, `disable-model-invocation: true`. It finds the branch's changes against the merge base with `origin/HEAD` (committed, uncommitted and untracked), reads ENGINEERING.md in full, reads each change beside its callers, drops any candidate whose reader cost it cannot name or that a plan decision settled, and reports findings ordered by cost with the skipped sections listed. It stops when ENGINEERING.md is missing.

## Evidence

User request, 2026-12-20.

## Result

One run on a Django branch (ar-exception-desk, workflow worker, Phase 1 working tree) gave two findings, an unnamed validation round-trip and an `Any`-typed agent parameter. `/review findings=` fixed both, and its round-2 reviewers passed.

## Watch

Findings that a plan decision had already settled: step 4 tells the skill to drop them.

## Back-out

Delete `claude/.claude/skills/reflect/`.
