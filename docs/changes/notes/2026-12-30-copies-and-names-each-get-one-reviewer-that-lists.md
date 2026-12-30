---
type: "Change"
change_type: "changed"
title: "Copies and names each get one reviewer that lists all it finds"
description: "One reviewer lists copies in app code, another every name and word, each in one open look without the reviewer core; each item gets an end by the session that reads the list."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-30T07:29:30-06:00"}
seq: 3
origin: "user"
kind: "user-rule"
components: ["agent/copy-reviewer", "agent/domain-language-reviewer", "agent/smell-reviewer", "agent/code-reviewer", "agent/test-reviewer", "agent/complexity-reviewer", "skill/close-branch", "skill/refactor", "skill/review", "skill/review-run", "skill/peer-review", "shared/review-loop", "shared/fork-runner", "shared/refactor-rows"]
evidence: ["user rule", "home evidence"]
watches: []
asked: "2026-12-30T09:56-06:00: the user ruled that copy-reviewer, domain-language-reviewer and close-branch ship, knowing that the trial closes missed their pass lines on two test apps: far fewer copies and names left on one, few fewer on the other, with one wrong join, some deleted tests and a higher price; before that the user ruled that names and words belong to the domain-language-reviewer alone and that copies get a reviewer of their own"
proof: ["agent-evals #1102, both reviewers on two finished changes, two looks each: 14.0 known problems found a pair of looks, 45.0 items, 4 of 180 items in tests or docs, 2.60 dollars a pair; one reviewer for both: 16.75, 43.0, 0 of 172, 1.52 dollars"]
unmeasured: "The glossary part of the domain-language-reviewer: neither practice change has a glossary. The twenty changes made after the close test. The audit prompt of /refactor. The new hand-off lines."
searched: {"by": "the session that wrote the change, with git grep for the reviewer names, naming, names and smell:S5", "others": ["agents/coder.md stays: the builder still writes by the names and copies rules", "skills/coder-core/quality-read.md stays: the builder reads its own names there", "skills/glossary/SKILL.md stays: the user runs it to set or unify terms", "opencode/.config/opencode/agents/smell-reviewer.md stays: the port is skipped on purpose"]}
queue: "1102"
---

## Change

- New `agents/copy-reviewer.md`: one look for what is in app code twice or more. No tests, docs, comments, migrations or generated files.
- `agents/domain-language-reviewer.md` is written by hand now, with no reviewer core and no pack. It looks for words that clash in app code on every branch, and holds added names and words against the repo's written naming rules, its glossary and the user's rulings. It runs on Opus, before on Sonnet.
- `smell-reviewer` keeps copies and the reuse search for test code, and written rules on layout, structure and comments. It judges no name.
- `/close-branch`, `/refactor`, `/peer-review` and round 1 of the review loop send both. Their lists carry no rule labels: the session gives each item its label, and `/close-branch` gives each item one of six ends.
- `/refactor` branch-prep prints no clone pairs, shapes or added functions any more, and the `HELPER TRIAL` line is gone. The scripts lose the code that only fed them. `refactor_flow.py helpers` stays.
- No reviewer looks for copies in docs. The close's review of its own fixes has no look for copies or names, except for a file that one of the two left unread.
- **Changed after the close test, so no run has them yet** (rulings of the lead session, 2026-12-30, most on seven gaps that a check by another agent found):
  1. Round 2 of the review loop sends both on the fix diff when a fix changed app code, and for files that one of them left unread. So `/cc`, `/pr-comments` and `/review findings=` look for copies and names too; before, they sent neither.
  2. Both name the files that they did not read. The unread-file check covers them, and in the close such a file goes to a fresh reviewer of the same kind.
  3. One file, `claude/.claude/skills/_shared/reviewer/copies-and-names.md`, says how a copy in app code, a name or a word is graded. The review loop, `/peer-review`, seeded findings, `/escape` and the refactor rows all use it.
  4. In the close, the smell-reviewer leaves copies in app code out of the quality checklist too.
  5. A name fault that is no clash and breaks no written rule has the kind `bad-name`, a test file's name too.
  6. The copy-reviewer also takes a business rule of the app code that stands again in a skill or doc a model acts on. That is the only changed sentence in the two reviewers' texts.
  7. The help of `log-review-finding` lists both reviewers and the kinds of a name finding.
  8. The names of test functions stay with the test-reviewer, the one exception to the rule on names. Its text says so.
  9. Both leave the plan's own files out, as every other reviewer does: a plan that quotes a retired word is no finding.
  10. The loop's text says that neither reviewer gets the notes. It said so in one place and the opposite in another.
  11. A helper with one place that belongs in a shared module is a finding on placement, listed once, and no copy.
  12. `/refactor audit` from a folder below the root names the right folder to all three.
  13. `/refactor audit` hands each pair of its clone search to the reviewer that may list it: a pair with test code to the smell-reviewer.
  14. `/refactor` has a way on for a finding that asks only for a new name.
  15. Every row of a second look names the base and the tree, so that a later escape can say why the review missed it.
  16. Both are told to run each command in the repo they review, which `/peer-review` keeps in a folder of its own.
  17. In the second round of a close, a file left unread goes to a fresh reviewer of the kind that left it. Before, only the code-reviewer went.
  18. A close logs an item that the ticket orders or that is no copy as settled, and one held for the user as an ask. Both read as open findings before.
  19. In round 2 the domain-language-reviewer goes along on any change when the repo has a glossary or a written naming rule, and the copy-reviewer on a skill or doc that a model acts on.
  20. Both get the commit where the branch left its base. With the base's name they also read what others had merged since.
- `/refactor` and `/peer-review` lose sentences that only described what their scripts print or what other texts say, to stay under the word limit.
- Files with changed text: `claude/.claude/skills/_shared/reviewer/copies-and-names.md`, `claude/.claude/skills/_shared/rules/graded-by.md`, `claude/.claude/skills/escape/SKILL.md`, `claude/.claude/skills/review-findings/SKILL.md`, `claude/.claude/agents/code-reviewer.md`, `claude/.claude/agents/complexity-reviewer.md`, `claude/.claude/agents/copy-reviewer.md`, `claude/.claude/agents/domain-language-reviewer.md`, `claude/.claude/agents/smell-reviewer.md`, `claude/.claude/agents/test-reviewer.md`, `claude/.claude/skills/_shared/fork-runner.md`, `claude/.claude/skills/_shared/refactor-rows.md`, `claude/.claude/skills/_shared/review-loop.md`, `claude/.claude/skills/_shared/reviewer/packs/code.md`, `claude/.claude/skills/_shared/reviewer/packs/domain-language.md`, `claude/.claude/skills/_shared/reviewer/packs/smell.md`, `claude/.claude/skills/_shared/reviewer/packs/test.md`, `claude/.claude/skills/close-branch/SKILL.md`, `claude/.claude/skills/peer-review/SKILL.md`, `claude/.claude/skills/refactor/SKILL.md`, `claude/.claude/skills/review-run/SKILL.md`, `claude/.claude/skills/review/SKILL.md`.

## Evidence

User rule: names and words have one reviewer.

## Result

The pair missed the line set before the run: 14.0 known problems a look on average, line 15. One reviewer with both questions found 16.75. Nearly the whole loss is on one of the two changes, where the pair found 7 and 7 and the one reviewer 13 and 12; copies and names both fell there. The split stays by the user's rule. The full test suite passes.

Two trial closes, one a side on each of two changes: clearly fewer known problems left on one, two fewer on the other, which missed the line set before the run. One wrong join, five deleted tests that left a gap, and a higher price. The user ruled to ship with these numbers in view.

Both sides of the close test had two lines that this change does not ship: one that lifts the screen limit for a subagent's report, one that calls a fork's stop a message to the user. A meter found no effect of them (agent-evals #1129), and both reviewers' own texts say that their list has no limit.

## Watch

Clashes of words and copies that reach the user after a close, and how many items of the two lists end `untrue` or `apart`.

## Back-out

Revert the commit.
