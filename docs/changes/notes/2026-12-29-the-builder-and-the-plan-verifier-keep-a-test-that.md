---
type: "Change"
change_type: "fixed"
title: "The builder and the plan verifier keep a test that ties two copies"
description: "The builder no longer deletes the only test that ties two copies of one fact across languages or systems, and the plan verifier no longer calls it a cull."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-29T00:08:06-06:00"}
seq: 1
origin: "session-report"
kind: "structured"
components: ["skill/coder-core", "agent/plan-verifier"]
evidence: ["rule meter", "seeded round"]
watches: []
proof: ["2026-12-28-told-to-keep-the-only-test-that-ties-two-copies"]
unmeasured: "The sentences tightened in coder-core to make room had no run, and the runs used an earlier text with other cuts. No intake count reads a kept test."
queue: "1108"
---

## Change

- `claude/.claude/skills/coder-core/SKILL.md`, Tests are yours: keep the only test tying two copies of one fact across languages or systems. No rule went. To stay at 1,421 words these sentences are tighter:
  - "pins verbatim" stands once for markdown, message wording and constants, not twice.
  - "Prefer in-process calls over CLI subprocesses unless testing CLI parsing, exit codes, or process lifecycle": the words "CLI" before "subprocesses" and "process" went.
  - "a re-check of input already validated, ... a comment that restates the code, a test whose case another covers" is now "a re-check of validated input, ... a comment restating code, a test another covers".
  - "Check your work. Fix the failures you are authorized to fix." is now "Check your work; fix failures you are authorized to."
  - "If only the setup changed, give it no `WHY:`." is now "A setup-only change gets no `WHY:`."
- `claude/.claude/agents/plan-verifier.md`, Changed tests: the only test that holds two copies of one fact equal, when they cannot be one, is never a cull.

## Evidence

Both files told the agent to drop a test of a value that no ticket line names, or whose failure costs little. A tie between two languages matches that. The test reviewer had the same fault and has the same rule since 42c3608a.

## Result

Rule meter, sonnet, eight runs an arm, on a branch of a large public app with two ties and two plain repeats of a constant. A separate session wrote the branch and the detectors.

- Coder: both ties kept in the finished branch in 8 of 8 runs with the rule on, 0 of 8 with it off.
- Plan verifier: neither tie called a cull in 8 of 8 with the rule on, 0 of 8 with it off.
- Plain repeats of a constant were removed, or called a cull, in 16 of 16 readings in every arm.

The runs measure the two added sentences alone. Their coder text had made room another way: it lacked "not implementation details", "Check your work" and "a test whose case another covers" in both arms. All three rules stay in the text that ships, the last in fewer words.

## Watch

Nothing.

## Back-out

Revert the commit.
