---
type: "Change"
change_type: "fixed"
title: "A review starts clean: shared prompt text first, walk notes out of the diff"
description: "Reviewers start only once the prompt text they share is written, and a review clears the walk's notes before it takes its diff. The stop rules of the two review runners stand once."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-29T14:59:01-06:00"}
seq: 12
origin: "session-report"
kind: "fix"
components: ["shared/review-loop", "skill/review", "skill/review-findings", "skill/review-run", "skill/pr-comments", "skill/close-branch", "skill/refactor", "agent/code-fork"]
evidence: ["transcript read", "judgment"]
watches: []
test: ""
searched: {"by": "a general-purpose subagent that did not write the texts", "others": ["skills/pr-comments/SKILL.md joined: it took line numbers and seeded before the walk was cleared", "skills/refactor/SKILL.md joined: the same no-target order stood twice", "agents/code-fork.md stays: it names what the fork may change, now the clearing too", "skills/close-branch/SKILL.md stays: the close clears the walk at its own start", "skills/code/SKILL.md stays: it binds the builder's session", "skills/_shared/walk.md stays: it owns the rule for a conflict"]}
queue: "1119"
---

## Change

**Shared prompt text**
- Text that several prompts share may stand in `prompt-parts.md` in the run folder. No agent starts before that round's Write of it succeeded. When Write is refused, the text goes into every prompt.
- A report that names a missing prompt file is no review and gets no run row. A fresh agent gets the same prompt once, with the shared text in it. A second such report ends the loop without credit.

**The walk of a stop**
- In round 1 the review loop runs `clear-review-notes` before it takes its diff. A conflict ends the run with the message, and the user runs the same command again once it is resolved.
- Notes that are only staged stop nothing: the result names those files, to stage again, on a new `walk:` line.
- `/review findings=` and `/pr-comments` clear the walk before they record a line number, since the notes shift the lines.

**Taken out to stay under the word ceiling, no order lost**
- What a review stop holds stood in `review-run` and `review-findings`; it now stands in `fork-runner.md`.
- The order to wait on an agent stood in the review loop and in `fork-runner.md`; the loop now points there.
- `/review` step 1 says once that a base command runs once, stops on its error and gives the loop's inputs.
- `/refactor` says once what a bare `simplify` or `audit` does.
- A finished `/review findings=` run has no `To go on:` line. The old text tied that to `credit: recorded`, which the loop never prints.

## Evidence

Trial runs of 2026-12-29. In a close, a hook refused the write of the shared prompt text; six reviewers started anyway and each reported the file missing, so the round ran without the repo's test limits and label rules. In a `/review` right after a `/code` stop, three of four reviewers reported the walk's notes as leftovers.

## Result

No session has run on the new texts. `clear-review-notes` was tried in a throwaway repo with staged notes and with an edited note, and its messages are the ones the loop names.

## Watch

-

## Back-out

Revert the commit.
