---
type: "Change"
change_type: "fixed"
title: "Explicit-base reviews record addendum coverage"
description: "Explicit-base reviews record addendum scope when the base is not proven to cover the whole branch and report the pinned commit range on either stop."
generated: {"by": "claude-code/gpt-6.3-astra", "at": "2026-12-17T08:26:27-06:00"}
seq: 1
origin: "session-report"
kind: "procedure-rule"
components: ["skill/review", "agent/review-loop", "script/log-review-finding"]
evidence: ["local replay", "test run"]
watches: []
asked: "2026-12-17: The user ruled that a correction after done gets an addendum review of only the commits since done."
proof: ["2026-12-17: /tmp/review-addendum-smoke.log records a disposable two-commit Git run of the draft explicit-base command, source-path lookup, seeded-findings command and JSONL writer. The plain and seeded procedure walkthroughs preserved base 1031e8a3bb76753f7f0277e83e0fd9ff55a73a9b through HEAD df01ccf27084364c165190a083aa7f3883cc8a01 across ask, a moved ref and done; the seeded stop said targeted, not reviewed, and wrote no dispatch row.", "tests/scripts/test_log_review_finding.py::ExplicitReviewBaseTest.test_a_partial_explicit_base_is_logged_as_an_addendum_with_its_commit feeds the classifier output to the real logger and checks the stored scope and SHA. Its failing-first run exited 1 because explicit-base did not exist."]
queue: "771"
---

## Change

Both plain and seeded `/review` resolve an explicit base once. Use the effective shared commit for the diff and the run row. If every best merge base is at or before the branch start, use `branch-exit`; if that cannot be proved, use `addendum`. Stop on invalid or unrelated refs. Keep the pinned range on resume and report addendum coverage separately from credit. The edited rules are `claude/.claude/skills/_shared/review-loop.md`, `claude/.claude/skills/review-findings/SKILL.md`, `claude/.claude/skills/review-run/SKILL.md`, and `claude/.claude/skills/review/SKILL.md`.

## Evidence

The old caller's literal `branch-exit` logged a run that read only the second feature commit. Replay ran the draft commands and walked both stop paths with their actual Git and logger output. No live slash skill or reviewer dispatch ran.

## Result

The persisted partial run had `scope=addendum` and the first feature SHA as `diff_base`. An alias for the whole base and a diverged default branch resolved to the branch start and kept `branch-exit`. With no discoverable default, the same valid alias produced `addendum`. Invalid and unrelated refs exited 2 without adding rows. The seeded no-review and empty-range walkthroughs reported targeted, not reviewed. Nothing changes when credit is required or when it is recorded.

## Watch

On the next live addendum that pauses for a ruling, compare both stop files with the pinned commit range and the reviewer dispatch rows. The local walkthrough did not observe model behavior.

## Back-out

Revert the classifier, scope vocabulary, logger safeguards and review instructions together. Existing rows need no conversion.
