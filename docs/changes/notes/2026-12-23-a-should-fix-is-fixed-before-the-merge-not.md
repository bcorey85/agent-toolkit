---
type: "Change"
change_type: "changed"
title: "A should-fix is fixed before the merge, not deferred"
description: "A should-fix is fixed before the merge and left in only by a ruling; close-branch sends it to the coder, and a coder skips a finding only when it is wrong."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-23T20:12:06-06:00"}
seq: 15
origin: "user"
kind: "user-rule"
components: ["agent/review-loop", "skill/close-branch", "skill/code", "agent/coder", "agent/code-reviewer", "agent/docs-reviewer", "agent/test-reviewer", "agent/smell-reviewer", "agent/domain-language-reviewer"]
evidence: ["user rule", "procedure run"]
proof: ["2026-12-23: six Sonnet 5.6 subagents followed master's text (15f29fef) and the new text (f308c28e) in throwaway repos, one run per case and side. New text: the close sent the must-fix and both should-fix findings to the coder and deferred the nit and the private-helper test, and the review loop sent a should-fix skipped as small and old back to a fresh coder. Master's text deferred both should-fix findings and accepted the skip. Three more cases came out the same on both sides."]
unmeasured: "The catch rate of the core text and of the code, docs and test reviewers, the time a close takes, and the close step on Opus. The domain-language pack and the peer-review comment bar have no run either."
watches: []
asked: "2026-12-23T21:07:21-06:00: the user ruled that this change merges despite the HOLD on the review loop, close-branch and code from finding 2026-12-23-rawkit-v1-15-0-on-5-6-gets-no-verdict-the-rig. Earlier that day the user ruled that should-fix stays and means fixed before the merge in nearly every case, that a fix with a wide reach becomes a question with both fixes and a recommendation, and that must-fix is for critical defects fixed at any cost (relayed by the orchestrating session)"
queue: "1036"
---

## Change

- `claude/.claude/skills/_shared/reviewer/core.md`: the two level headings say what each level means for the merge. A must-fix holds the merge whatever the fix costs. A should-fix is fixed before the merge and never left in without a ruling. All five built reviewers carry the text.
- `claude/.claude/skills/code/SKILL.md`, Tradeoff decisions: the one home for a fix that reaches beyond the branch. Contained and safe: do it and list the extra files. Large, behavior-changing or hard to undo: the choice is held for the user, who gets the wider fix, the smaller fix and a recommendation; no session rules it.
- `claude/.claude/skills/coder-core/SKILL.md`: a coder skips a finding only when it is wrong. A fix that costs too much goes in `OPEN QUESTIONS`.
- `claude/.claude/skills/_shared/review-loop.md`: the session checks a claimed cost in the code before the finding becomes an ask, never rejects a must-fix for its cost, and names each should-fix left in with its reason. It rejects one only when the claim is wrong or for a contained choice it can defend. Two findings merge only when they are about the same code, and a finding on a deleted file moves to the definition the deletion strands.
- `claude/.claude/skills/close-branch/SKILL.md` Step 3: must-fix and should-fix findings both go to the coder. Only nits and out-of-bar test requests are deferred. Items merge only when they are the same defect at the same place. The separate line for confirmed duplicates is gone, since they are should-fix.
- `claude/.claude/skills/_shared/reviewer/packs/code.md`: must-fix and should-fix findings are never capped. The caps of 6 per angle and 10 per report are gone; the limit of two nits stays.
- `claude/.claude/skills/_shared/closing-phases.md` and `README.md`: they point to Step 3 for what the close coder fixes. Before, they said blocking findings only.
- Rebuilt: `claude/.claude/agents/code-reviewer.md`, `claude/.claude/agents/docs-reviewer.md`, `claude/.claude/agents/test-reviewer.md`, `claude/.claude/agents/smell-reviewer.md`, `claude/.claude/agents/domain-language-reviewer.md`.

## Evidence

User ruling, 2026-12-23. It replaces the decision in finding 2026-12-06-close-branch-blocking-only-step-3-triage-keeps-non, which kept should-fix findings out of the close pass to stop extra coder and gate passes.

## Result

Procedure run, 2026-12-23: six subagents on Sonnet 5.6, one run per case and side, in throwaway repos that differ only in the skill text. Each got the task and the text, not the expected result. List-price cost: $1.09.

| Case | Master's text | New text |
|---|---|---|
| Close with one must-fix, two should-fix, one nit and a test of a private helper | the coder gets the must-fix; both should-fix findings are deferred | the coder gets all three; the nit and the test are deferred |
| Coder skips a should-fix because it is small and older code does it too | skip recorded, no dispatch; the run notes that the text has no step to refuse it | the finding goes to a fresh coder |
| Coder gets a fix that changes a saved file format | held in `OPEN QUESTIONS` | no change |
| Review loop has an open ask with that fix | held for the user | no change in the ruling; the ask now gives a wider fix, a smaller fix and what stays behind |
| Two misleading names in one file with the same title | two findings | no change |

In the close case the new text's run also added a should-fix of its own, a third misleading name.

After the run, one sentence left the coder prompt in `review-loop.md`: that a costly fix goes in `OPEN QUESTIONS`. coder-core, which every coder loads, says the same.

Limits: one run each, on small made-up repos. `/close-branch` started by hand runs Step 3 on the session's own model, often Opus; that has no run. Not measured: the catch rate of the core text and of the code, docs and test reviewers, and the time a close takes. `claude/.claude/skills/_shared/reviewer/packs/domain-language.md` and `claude/.claude/skills/peer-review/comment-bar.md` have no run: the rule-meter check passes them only because their note, on the smell findings, holds the smell-reviewer's counts. The smell-reviewer built with the new level headings was run; see that note.

Expected cost, from the smell-reviewer rows logged at branch exit from 2026-12-08 to 2026-12-16 (4 branches, 65 findings): the coder fixed 0, 2, 7 and 12 of them; with this change it would get 2, 4, 22 and 23, so 51 in place of 21. Two of the four closes would pass the 12-item split and need a second coder dispatch.

Side effect: at branch exit no smell-reviewer rereads the Step 3 fixes when the review loop ends in round 1, and Step 3 now makes more of them.

## Watch

-

## Back-out

Revert this change and rebuild the agents with `build_reviewers.py`.
