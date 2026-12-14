---
type: "Change"
change_type: "changed"
title: "One native-shaped code-reviewer replaces round one's two lens code-reviewers"
description: "Round one of the review loop sends one code-reviewer that runs the state and inputs lenses as two angles in one context, with its rubric and premise check inline and non-blocking findings capped, in place of two lens code-reviewers."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-13T21:48:00-06:00"}
seq: 19
origin: "user"
kind: "structured"
components: ["agent/code-reviewer", "agent/review-loop"]
evidence: ["bench run"]
watches: []
asked: "2026-12-13: user asked to bring the custom review closer to native's cost shape without losing our rubric, with blocking findings never capped and structure reviewed once per round."
proof: ["2026-12-13-one-native-shaped-code-reviewer-matched-the-two"]
unmeasured: "Parts the bench could not test: structure findings lost when the code-reviewer skips Step 3 beside a smell-reviewer (the bench scored key bugs only); the 6-per-angle candidate cap, which leaves no trace in a report; and the unasked-files rule (code:S3), which still runs (moved to Step 2) but needs a plan, and no bench prompt named one, so it is untested. The report cap also binds round 2, /peer-review and the scripted path, which the bench did not run. The clauses restored after the bench (the moved checks, the Rubric clauses and the one-finding-per-defect sentence) were not benched."
queue: "585"
---

## Change

`claude/.claude/skills/_shared/review-loop.md`: on a round-one diff of more than one file and 10 or more added lines, the loop sends one `code-reviewer` in place of two. The prompt gives it both lens texts as Angle 1 (state) and Angle 2 (inputs) and tells it to finish both and then follow its Angles, caps and ranking section. When a smell-reviewer runs that round, the prompt adds `A smell-reviewer runs this round: skip Step 3.` The label tail sends the code-reviewer to the Rubric in its own instructions. The helper lookup and row lines lose their per-lens wording.

`claude/.claude/agents/code-reviewer.md`: the pointer reads of reviewer-calibration's Verify the Premise section and of severity-core with the code and smell packs become inline Verify the Premise and Rubric sections. They use the same rule IDs, which check-labels still validates against the core and packs, and they keep #603's no-level rule. A new Angles, caps and ranking section says blocking findings are never capped, and non-blocking findings are capped at 6 per angle and 10 per report, with nits cut first. Step 3 is skipped when the prompt says so. The `Repo root:` line stays.

`claude/.claude/skills/_shared/severity-core.md` now says that code-reviewer's Rubric section condenses it and the code and smell packs, and changes with them; `claude/.claude/skills/_shared/reviewer-calibration.md` now says that code-reviewer carries its own copy of Verify the Premise Before Flagging, and that the two copies change together.

Step 2 now carries the Comments and Unasked-files checks so a smell-reviewer round keeps them, and the Rubric restores the bare-key, deferral and zero-sample clauses from the core and code pack.

Deleted: the second lens code-reviewer dispatch in round one, and code-reviewer's runtime reads of severity-core.md, the code and smell packs, and reviewer-calibration.md.

## Evidence

Bench run on 40 real-escape defect trees plus 10 controls, report only, blind graded (finding 2026-12-13-one-native-shaped-code-reviewer-matched-the-two). It ran with the prompt change as written against the pinned toolkit, and it is rebased here onto #603's label tail.

## Result

Bench, new text (on) against master's two lens code-reviewers (off): key bugs caught 23 of 40 on, 21 of 40 off (McNemar p=0.50). Control false labels were 1 of 10 on and 1 of 10 off. Code-reviewer cost was $0.51 on and $1.16 off per review. One tree (gamerhq-158) that only the off arm caught, and then only partially, goes to the user.

Smoke run of one defect tree (nexus-new-2699, 2 files, 755 added lines) on a freeze of this branch (80c89079), report only: one code-reviewer dispatch, alongside docs, test, domain-language and smell reviewers. Its prompt carried both angles and the skip-Step-3 line. It spawned no subagent and read none of the severity or calibration files. Its own check-labels call exited 0 on the first try (3 findings), and the loop's Step 4 check passed on the first try too.

## Watch

Structure findings per standalone round 1 in work logs, before and after: code-reviewer `[smell]` plus smell-reviewer findings. Also watch for any report that drops a blocking finding against the caps.

## Back-out

Revert the hunks in code-reviewer.md, review-loop.md, severity-core.md and reviewer-calibration.md together. The two-lens dispatch and the pointer reads come back as one unit.
