---
type: "Change"
change_type: "changed"
title: "The coder leaves one version of what it adds"
description: "Before hand-back the coder checks its diff for second versions of each value, message, helper or block it added, and keeps one; the review loop's fix brief counts that as part of the fix."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-23T16:04:28-06:00"}
seq: 8
origin: "research"
kind: "user-rule"
components: ["agent/coder", "agent/review-loop"]
evidence: ["rule-meter", "user request"]
watches: []
test: ""
asked: "2026-12-23T16:28:53-06:00: the user ruled that the fix-brief sentence ships despite the HOLD of finding 2026-12-23-rawkit-v1-15-0-on-5-6-gets-no-verdict-the-rig on agent/review-loop, which is unrelated, knowing that the sentence is not measured (relayed by the orchestrating session). Earlier that day the user approved the coder rule on condition that builds with it leave clearly fewer copies."
unmeasured: "The rule meter measured the coder paragraph at 3 builds a side, under the 8-run floor of a structured proof. The review loop's fix-brief sentence was not in that test. No intake number reads second copies."
---

## Change

- `claude/.claude/agents/coder.md`: a last paragraph has the coder check its diff for second versions before it hands back. It looks in the files it opened, then searches the repo, keeps one version and uses it at every site. Code that only looks alike and expected values written out in tests stay apart. A merge that would change a public contract or an AC is reported as a `PLAN-IMPACT`.
- `claude/.claude/skills/_shared/review-loop.md` § Step 5, the fix brief: one sentence says that leaving one version of what the fix adds or changes is part of the fix. It points at the coder's check and does not repeat it.

The coder briefs in `/code`, `/refactor` and `/close-branch` do not carry the "do not refactor surrounding code" limit, so they are unchanged.

## Evidence

rule-meter: scenario EX02 (seal b947ad2b), the InvenTree repo, coder on claude-sonnet-5-6, 3 builds a side. The coder paragraph is the tested text, copied exactly.

user request: the user's condition was clearly fewer copies in builds with the rule.

## Result

| | with the rule | without the rule |
| --- | --- | --- |
| second copies left | 1 of 12 chances (0, 1, 0) | 10 of 12 chances (2, 4, 4) |
| output tokens, all builds | 67k | 69k |

- An outside read calls 2 of the 10 too strict, which leaves 8 against 1.
- The look-alike control stayed apart in all 6 builds, and every job worked.
- Production lines changed rose 29% with the rule.

Limits: one brief, few builds, and no fix pass from the review loop. The fix-brief sentence was not in EX02: nothing measured it.

## Watch

None: see `unmeasured`.

## Back-out

Delete the last paragraph of `claude/.claude/agents/coder.md` and the last sentence of the "Fix only the findings listed below" paragraph in `claude/.claude/skills/_shared/review-loop.md`.
