---
type: "Change"
change_type: "changed"
title: "What a plan showed is ruled, one rule names a cull, and the reviewers' texts lose their doubles"
description: "Settles 36 places where two toolkit texts ordered different things, or said one rule in two forms. What a plan showed is ruled once the build starts, one rule says which test is a cull, and the reviewers' texts lose their doubles."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-29T13:28:07-06:00"}
seq: 8
origin: "user"
kind: "user-rule"
components: ["agent/coder", "agent/code-reviewer", "agent/smell-reviewer", "agent/test-reviewer", "agent/docs-reviewer", "agent/plan-verifier", "skill/code", "skill/close-branch", "skill/eng-spec", "skill/refactor", "skill/review", "skill/review-findings", "skill/pr-comments", "skill/hillclimb", "skill/test-audit", "skill/cc", "shared/review-loop"]
evidence: ["user rule", "judgment"]
watches: []
asked: "2026-12-29: the user asked why not every rule found twice was fixed; every row a second search found is now fixed, small ones too"
unmeasured: "No session has run on the new texts and the rule meter did not run. Each changed order is a ruling, not a result."
queue: "1111"
---

## Change

A second search for texts that order different things or say one rule twice confirmed 95 places. This change settles the 36 with high or medium harm. The other rows follow.

**Orders that contradicted each other**
- **What the user accepted with a plan is ruled** (`rules/who-rules.md`). What a plan's handoff listed under "Check these" is not asked again by the builder or the close. Before, planning said that no reply was needed, and the builder still held access, glossary words and choices that are costly to undo.
- **One rule on which test is a cull** (`rules/cull.md`). A test of message wording, of a private helper, of a default value and the like is a cull without a surviving test beside it. The verifier said it was none, so a test that the test reviewer had deleted came back as `partial` and blocked the close. The first smoke test of a unit is never a cull. The builder reads that same file in place of a shorter list of its own. The happy-path test of a ticket AC stays never a cull.
- The coder may delete an older test that the user accepted as a cut in `cull-all`.
- A reword of an AC that changes no result is the session's to rule, whoever owns the AC.
- The orchestrating session rules on the scripts' `CLAUDE.md` in every text that lists protected files.
- `Status`, `Supersedes` and `PR` in an older decision record may change, as the ADR template says. The review loop and the close forbade it.
- A stop or cancel ends a review run while an agent still works.
- A stale copy of a deleted value in an unchanged file is graded. One line of the code reviewer's pack ruled it out.
- `/refactor`'s script no longer sends every ask to the user, nor asks for escape rows that `/refactor` does not write. The helper search follows the repeat rule for older code.
- A skip for size, timing or old code goes back to a fresh coder. Before, it could become an ask.
- A fix covers every site with the same defect, also in the prompt that says to fix only the listed findings.
- A lane decides a small, safe edit outside its brief's files by **Tradeoff decisions**. It no longer stops for it.
- `/cc` clears its comments after `/review` hands back. A change that is still open stays in the queue.
- The close publishes the checked commit with `push_branch.py --no-pull`, sends a file still unread to its Step 4, and counts new unstaged files in its last checks.
- `/review phase=<N>` says that it runs checks and sends no reviewer.
- Only inline Aikido comments get a reply. One reply to a review body failed and took the later ones with it.
- `/hillclimb`'s bar holds against the rule to queue every bug noticed.
- A person's word that a check passed is its proof, in the proof file as in the close.
- The review loop writes `result=` with underscores. With spaces and no quotes the writer refused the row.
- Also joined: step 16c for STANDARD, a relayed answer in the decision log, who builds a plan, a move that the repeat rule holds, which rule files the code reviewer reads, and when the plan folder stays without an ADR.

**One home**
- `rules/comments.md` is gone. The rule stands in the global `CLAUDE.md`, which the builder and the reviewers already load.
- The structure reviewer's six structure rules said again what smell:S1 to S5 say. What only they held moved into those rules. Its report form no longer lists each rule's evidence.
- Doubles between the reviewers' core and the packs for code, tests and docs are gone, and so are those inside the test pack.

## Evidence

The rows and their verdicts come from a judge that wrote none of the texts. The same judge checks each row against this change. The three rows on what planning shows follow the user's ruling of 2026-12-25. No gate gets looser.

## Result

Not measured. The agents, skills and rules, `CLAUDE.md`, `display.md` and `orchestration.md` together go from 90,199 to 88,142 words. They stood at 89,073 before the round that gave each rule one home.

## Watch

-

## Back-out

Revert the commits.
