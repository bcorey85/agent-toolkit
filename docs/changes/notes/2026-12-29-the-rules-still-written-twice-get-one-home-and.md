---
type: "Change"
change_type: "changed"
title: "The rules still written twice get one home, and each word one meaning"
description: "The rules that still stood by hand in several texts after the first round now stand once in skills/_shared/rules/, or in the text that owns them. Where two texts gave different orders, one is gone. Gate, ledger, walk, blocker and critical each keep one meaning."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-29T11:13:36-06:00"}
seq: 6
origin: "user"
kind: "user-rule"
components: ["agent/coder", "agent/code-reviewer", "agent/smell-reviewer", "agent/test-reviewer", "agent/plan-verifier", "skill/code", "skill/close-branch", "skill/eng-spec", "skill/refactor", "skill/peer-review", "skill/commit", "shared/review-loop"]
evidence: ["user rule", "judgment"]
watches: []
asked: "2026-12-29: the user asked that each toolkit rule gets one written home, after three rules were found drifted or in conflict in one morning"
unmeasured: "No session has run on the new texts and the rule meter did not run. Each changed order below is a ruling, not a result."
queue: "1111"
---

## Change

**One written home, filled into each place** (new files in `skills/_shared/rules/`)
- `routes.md`: every route to a record, unchanged files included. It fills the builder's **Paths**, the code reviewer's Step 4 and `plan-verifier`. Each had a list of its own, and none held all routes. The close's security block now points to Step 4.
- `names.md`: the builder's rule on names, with the "second word" rule that only the structure reviewer had. smell:S5 checks that same rule. It still flags a name that misleads about what the thing does. It now also flags an id named like the object, a changed meaning under an old name, and a file named for a ticket.
- `comments.md`: fills the builder's core and smell:S6.
- `formatter.md`: only a formatter the repo itself runs, and only on the files you edited. The builder had the second half, the review loop the first.
- `test-files.md`: one size, 600 lines. The builder's core said 600 to 800, the test reviewer 500 for a shared helper file.
- `private-words.md`: one list of words that never go into committed code. It fills the builder's core and `code-vocabulary.md`.
- `helper-placement.md` now also says that a helper joins the concept module of its domain. The builder's own copy and the structure reviewer's seventh rule are gone.

**Texts that gave different orders**
- Commits: a plan folder that planning commits needs no permission. `/code` § Commits says so, and the Pi prompt points there.
- `/refactor` drops a move that changes only the shape, unless smell:S4 asks for it. Before, it dropped each one, also the ones its own reviewer asks for.
- The reviewers' core names its exception: a finding on a pack's "Never graded" list is left out, not filed lower.
- `/peer-review` keeps each finding's level, structure included. Before, structure never held the merge there, but it did in the core.
- `/commit` takes the subject form from `orchestration.md`. The rule that the first commit repeats the branch name is gone.
- `toolkit-writing` asks for the work-log count before a rule is cut, then the rule meter.
- `/hillclimb` saves its whole report in a file and shows it on one screen. `/triage` puts its open question last.
- `/interview` and planning each say which case they are for: a wish nobody wrote down is heard first, a ticket gets a proposal first.
- `/cc` asks what `who-rules.md` leaves to the user, besides steps that cannot be undone and comments with two readings.
- The review loop calls a failure older than the change only by the close's test on a copy of the base. The builder names a failing check it skips.
- The check logs of `/code` go in the run folder. A subagent's go to `/tmp`.
- The builder's core no longer says "report unresolved architectural decisions without making them". `/code` § Tradeoff decisions says which choices are held, and the core already sent the builder there.
- The builder backs a changed assertion as Intent step 3 of the test reviewer's pack says.

**One word, one meaning**
- "Gate" no longer names a reviewer, a review step or a question. Script names and comments, `gate=` keys, the plan's `— gate:` mark and `/stage`'s gate field stay.
- `03-decisions.md` is the "decision log" everywhere, no longer "the ledger". The test reviewer's per-test list is the "cull ledger".
- "Walk" for the check of ticket promises is now "check". The review notes keep the word.
- "Critical" no longer stands beside must-fix. "Blocker" in the review loop is only its `blocker:` line, and `/peer-review` says must-fix. The `[blocker]` flag stays, because scripts read it. So does `advisory`, the scripts' word for a nit.

## Evidence

The rows come from the list of rules that stood in several texts, made for #1111. The orchestrating session ruled on 2026-12-29 that the rows left over are joined too. No gate, hook or script changes. A reader who did not write the texts compared them with the old ones twice; the faults found are fixed.

## Result

Not measured. The agents, skills and rules, `CLAUDE.md`, `display.md` and `orchestration.md` together go from 89,073 to 90,057 words, because each place now holds the whole shared rule.

## Watch

-

## Back-out

Revert the commit.
