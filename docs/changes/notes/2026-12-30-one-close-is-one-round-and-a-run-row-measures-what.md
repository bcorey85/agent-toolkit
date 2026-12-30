---
type: "Change"
change_type: "fixed"
title: "One close is one round, and a run row measures what its reviewer read"
description: "A close counts one review round once, a run row measures the tree its reviewer read, /stage shows an import that runs code, and two blanks behind a heredoc's semicolon are read like one."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-30T07:54:55-06:00"}
seq: 2
origin: "session-report"
kind: "fix"
components: ["skill/close-branch", "shared/review-loop", "script/log-review-finding", "skill/refactor", "skill/test-audit", "skill/stage", "script/bash-safety-gate", "script/git-discipline-gate", "skill/cc", "skill/review-findings"]
evidence: ["reproduction", "fresh readers"]
watches: []
test: "tests/scripts/test_log_review_finding.py::TestAuditRowTest.test_a_run_logged_after_the_fixes_measures_and_keeps_the_tree_the_reviewer_read"
asked: "2026-12-30T08:06-06:00: the user approved landing these repairs, the changes to close-branch, the review loop, refactor and git-discipline-gate included, whose newest findings are on HOLD"
searched: {"by": "an Explore subagent that did not write the texts", "others": ["skills/close-branch/SKILL.md joined: its Step 1 said to keep the printed row that Step 5 no longer uses", "skills/_shared/review-loop.md joined: it did not say which tree a round read", "skills/review-findings/SKILL.md joined: it named only a /cc comment, so a PR comment on a /reflect finding had two answers", "skills/pr-comments/SKILL.md stays: it sets the same values for its own items", "skills/escape/SKILL.md stays: it logs only defects, another input"]}
---

## Change

A check of v2.24.0 by a session that did not build it found these. Each was reproduced first.

- **One close round was logged as two.** The close wrote its rows with `iter=1` and the smell reviewer's with the `iter=0` that `branch-prep` prints. All rows of the close now take the review loop's form (`claude/.claude/skills/close-branch/SKILL.md`).
- **A run row measured the fixes too.** The rows are written after the edits, and the size was taken then. `log-review-finding` takes `read_tree=<tree>`: the size is measured to that tree, and the row's snapshot is that tree. `branch-prep` prints it. The close, the review loop (`claude/.claude/skills/_shared/review-loop.md`) and the test audit (`claude/.claude/skills/test-audit/SKILL.md`) save the tree before they send a round, and pass it.
- **`/stage` staged an import that runs code.** In an index file `import ('./register.js')`, `import /* c */ './register.js'` and `import {} from './register.js'` counted as a plain import. They now go to the person to read, `export {} from` too.
- **Two blanks behind `<<'E';` made both gates call a command unreadable.** Any number of blanks is now read like one.
- **`/cc` and `/review findings=` both said which finding counts as the user's.** Only the second says it now (`claude/.claude/skills/cc/SKILL.md`, `claude/.claude/skills/review-findings/SKILL.md`).

## Evidence

| Case, in a throwaway repo | v2.24.0 | Now |
|---|---|---|
| Rounds of one close with a code and a smell reviewer | 2 | 1 |
| Size of a 3-line change, logged after a 1-line fix | 4 | 3 |
| Index files with an import that names nothing staged unseen, of 6 | 6 | 0 |
| Named, star, type and re-export index files staged | all | all |

A fresh code reviewer found three gaps in the first version: two rounds whose tree was not saved, and the empty braces. All three are closed. It found no way past the gates.

Eight commands, each with one, two and four blanks behind the semicolon, got the same answer from both gates at every width.

## Result

Measured on the cases above. No session has run a close on the new texts yet.

## Watch

- `<<'E';echo` with no blank stays refused: there is no room for a form of the same length.
- Rows written by v2.24.0 keep their numbers.
- When git cannot save the tree (an unreadable file), `branch-prep` says so and prints a row without `read_tree`.
- A search for `BASH_ENV=/dev/stdin` stays refused. Letting it through opened a way to set it for real.

## Back-out

Revert the commit.
