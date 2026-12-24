---
type: "Change"
change_type: "changed"
title: "Unused code the diff adds or strands is a must-fix from the smell-reviewer"
description: "smell:M3 makes code proven unused a must-fix when the diff adds it or removes its last use; other dead weight stays smell:S3."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-23T15:27:32-06:00"}
seq: 7
origin: "user"
kind: "user-rule"
components: ["agent/smell-reviewer", "skill/peer-review", "skill/refactor"]
evidence: ["user rule"]
watches: []
asked: "2026-12-23T17:57:42-06:00: the user ruled that the branch lands, including /refactor deleting a test whose only subject is proven unused code, despite the HOLD of finding 2026-12-23-one-collapse-pass-on-a-messy-module-made-its on skill/refactor, which is about the token cost of cleanup passes and unrelated (relayed by the orchestrating session). Earlier that day the user ruled that code proven unused is a must-fix, that the reviewer must show that nothing uses it, and that older unused code the branch did not touch never blocks; the same day the user ruled that in every repo /refactor may delete a test when the only thing it tests is proven unused code that the same change deletes"
queue: "1028"
---

## Change

- `claude/.claude/skills/_shared/reviewer/packs/smell.md`: new rule smell:M3. Dead weight that the diff adds, or strands by removing its last use, is must-fix when the finding carries its proof: the search and its zero count, or, for a branch or guard that cannot run, the contract line that rules the case out. A test of the code itself is not a use. A use by string, registry, route, signal, template or framework hook is.
- Any other dead weight the diff adds or makes redundant stays smell:S3 at should-fix.
- The tag line lets smell:M3 carry `[blocker]`, and the report template has a line for it.
- `claude/.claude/agents/smell-reviewer.md` is rebuilt from the pack.
- `claude/.claude/skills/peer-review/comment-bar.md`: a finding its pack rule grades must-fix is kept, with its proof. Before, none of the bar's questions fitted unused code, so `/peer-review` could drop it.
- `claude/.claude/skills/refactor/SKILL.md`: the ban on deleting tests gets one exception, for a test whose only subject is code that the reviewer proved unused and the same change deletes. A test that also covers live code stays, as does the unused code it covers, and the coder stops and reports both, naming the part of the test that would have to go. The coder gets the section itself, not a second wording. The report names each deleted test with the code it tested, and the `/review` handoff lists them as `prior findings:` with the finding that proved the code unused, so the test reviewer does not ask about them again.

## Evidence

User rulings, 2026-12-23: the must-fix level, and the `/refactor` test exception. Without the rule the reviewer found the planted unused code and graded it should-fix (Result).

## Result

Rule meter SM06, scorer seal e54e6cd3, one InvenTree diff with four planted unused items and controls, claude-opus-5-6, 8 reviews:

| Reviewer text | Reviews that file all four as must-fix with proof |
|---|---|
| Rule on, as shipped | 2 of 2 |
| Rule on, before a one-line correction | 3 of 3 |
| Rule off | 0 of 3, all four found at should-fix |

No review raised a control. The text before the correction also lost a correct smell:S3 finding in 3 of 3 reviews, a call the diff made redundant. The shipped text brought it back in 2 of 2.

Limits: one diff and few runs. The runs measure the level, not detection. The comment bar line and the `/refactor` exception were not metered. The pack's older Evidence line still asks for a reference count for every dead-code claim, while smell:M3 also accepts a contract line, and smell:S3 a cited line for a redundant statement; the text ships as tested.

## Watch

-

## Back-out

Revert this change and rebuild the agent with `build_reviewers.py`.
