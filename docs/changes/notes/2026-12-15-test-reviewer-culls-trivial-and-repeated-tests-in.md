---
type: "Change"
change_type: "changed"
title: "Test reviewer culls trivial and repeated tests in every review and checks changed expectations"
description: "The test reviewer now culls trivial and repeated tests in every review round, flags unbacked changes to existing expectations and wrong test boundaries; its missing-test rules are unchanged."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-15T21:50:25-06:00"}
seq: 1
origin: "user"
kind: "user-rule"
components: ["agent/test-reviewer"]
evidence: ["user preference", "bench smoke"]
watches: []
asked: "2026-12-16: the user told the orchestrating session to merge the new test-reviewer agent for the morning release. 2026-12-15: The user has too many tests at work and asked to rework the test-reviewer from the testing section of ENGINEERING.md (what failure would this test catch?), smoke it lightly and ship it, then read the effect from the work-log test-review census."
proof: ["~/dev/evals/testrev2 (run.py), 2 reps per arm, shipped reviewer vs this text, Sonnet: TK05 trivial-test plant culls 5 of 6 trivial tests against 0 of 6 (the shipped reviewer instead asked for 1 more audit test); TK04 repeated-guard plant passes 2 of 2 in both arms; widenarrow TLDR-3-1 and TLDR-2-1 keyed should-fix test gaps 1 of 10 cells in both arms, pre-sorted fixture caught 2 of 2 in both arms."]
unmeasured: "The smoke ran 2 reps on 4 fixtures and does not show whether total test lines at work fall or whether quality holds; agent-evals #743 reads the work-log test-review census before and after."
queue: "740"
---

## Change

`claude/.claude/agents/test-reviewer.md`: the cull check (Step 5) now runs on every test the diff adds in any scope that has a diff, not only in `branch` scope, so the review loop's rounds cull too. Its rules are inlined from the test-intent reviewer and name always-cull shapes: initial or default state, a plain setter or getter, static rendering, a mock's exact call arguments, a self-mock or private-helper call, verbatim wording or a copied constant. `claude/.claude/agents/test-intent-reviewer.md` Step 4 gets the same four new shapes, so both reviewers cull by one list; the rule stays inline in test-reviewer because a pointer to the test-intent paragraph culled 1 of 6 trivial tests on the TK05 plant against 5 of 6 inline. `claude/.claude/agents/code-reviewer.md` and `claude/.claude/agents/smell-reviewer.md` now name the test-reviewer as a culling seat too. A new Step 3d files an assertion the diff changed in a pre-existing test (expected value, loosened or deleted assertion, mocked failure, skip, refreshed snapshot) when no ticket or plan line backs it. Step 3d asks for the old expectation back as a `fix`, or files an `ask` when the source behavior changed too; a prior review finding counts as backing. Step 4 adds wrong-boundary findings: mocking our own code, testing the framework, faking the database where the query is the behavior. A cull only a mutation can decide is an `ask`, never a `fix`, since the review loop sends every `fix` to a coder. The test severity pack (`claude/.claude/skills/_shared/severity-packs/test.md`) grades the new findings as should-fix so the loop sends them on: test:S4 adds sibling-less always-cull shapes, test:S3 adds unbacked changed expectations and wrong boundaries. `/audit review` (`claude/.claude/skills/audit/review.md`) counts test-reviewer culls beside `/test-audit` culls. Missing-test rules are unchanged.

## Evidence

User preference and a smoke on four fixtures (see proof). The missing-test rules are kept as shipped because a first rewrite that narrowed them filed fewer keyed gaps.

## Result

Same keyed test-gap catches and pre-sorted fixture catches as the shipped reviewer on the smoke; trivial tests culled where the shipped reviewer culled none.

## Watch

agent-evals #743: rerun `bin/work_test_review.py` at work every few days; cull findings should appear in review-loop rounds and test lines per code line should fall, with gap findings steady.

## Back-out

Revert the commit.
