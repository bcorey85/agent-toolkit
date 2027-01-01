---
type: "Change"
change_type: "changed"
title: "Every page opens with one head, and a phase stop says first how the code works now"
description: "A phase stop opens with what the user has now and how the code works now. Every page of planning, building and closing opens with one head. What only a script reads leaves the page. Two ideas worth learning and one question to recall close the phase stop."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2027-01-01T09:01:55-06:00"}
seq: 1
origin: "user"
kind: "user-rule"
components: ["skill/code", "skill/close-branch", "script/waiting-stops"]
evidence: ["user rule", "script test"]
watches: []
proof: ["one run on a saved phase of a real ticket, 2027-01-01: the session that built it, cut at its old stop, read the new text and wrote page and reply in 1.5 minutes; waiting-stops listed the page and the learning log holds its two lessons"]
asked: "2027-01-01: on a sample of a real phase: one head on every page, how it works now right under it, no line on green tests, no path that cannot be opened, lessons that help outside this language with one question to recall, an optional section for results, and hook blocks off the page"
unmeasured: "No session has written a close report by these words yet. No plan has been written with the new head."
searched: {"by": "a second session read every skill, agent, script, test and the README for the old forms and for second homes", "others": ["skills/_shared/plan-format.md joined: its own plan head goes, it points to page-head.md", "skills/eng-spec/templates/spec-template.md joined: points to page-head.md", "skills/eng-spec/phases/5a-breakdown.md joined: the ruling is the head's Status line", "skills/_shared/walk.md joined: a walk stop is a step of how it works now", "skills/code/page-look.md stays: its dated line rules on one section, not on the page", "skills/review-run/SKILL.md stays: a review stop is the list of asks of a review, not a page of this kind", "skills/adr/adr-template.md stays: an ADR keeps the form of its repo"]}
queue: "1154"
---

## Change

- **One head,** in `claude/.claude/skills/_shared/page-head.md`: where, what needs the user, riskiest, what go starts, size only when over the forecast, status on plan pages. Empty lines are left out and the order never changes.
- **The phase stop,** in `claude/.claude/skills/code/SKILL.md`: its title says what the user has now. How it works now comes first, its steps are the notes in hunk, in the same order, with each note that hunk refused below. Then results when the phase measured something, open problems, the user's call, and the rest.
- **Off the page:** green tests, hook blocks and tool trouble, and every path outside a code block.
- **Worth learning** replaces the features of the language: at most two ideas that help in another project, and one due question from the learning log that `/cc` already fills. `learning_log.py recall` takes the question that waits longest and counts it as remembered, so it stands on one page only; the word forgot brings it back the next day, as the page says. A page asks a card four times.
- **Script facts:** `waiting-stops --wait` checks the page, writes its facts to a .json file beside it and keeps the copy. `--answered` ends the wait. Older stops, with the mark in the page, are still read.
- **The close report** is the same page for the whole branch, with a short message. Its full lists stay in the close's own file, the lines of the walk too.
- **Plans, criteria, decisions and research** open with the same head. The plan's `ADR:` line is read in the new and the old form.

Files: `claude/.claude/skills/code/SKILL.md`, `claude/.claude/skills/close-branch/SKILL.md`, `claude/.claude/skills/_shared/page-head.md`, `claude/.claude/skills/_shared/walk.md`, `claude/.claude/skills/_shared/plan-format.md`, `claude/.claude/skills/architect-core/SKILL.md`, `claude/.claude/skills/eng-spec/templates/spec-template.md`, `claude/.claude/skills/eng-spec/phases/5-interview.md`, `claude/.claude/skills/eng-spec/phases/5a-breakdown.md`, `claude/.claude/skills/eng-spec/phases/6-finalize.md`, `claude/.claude/agents/spec-criteria.md`, `claude/.claude/agents/spec-research.md`.

## Evidence

The user, 2027-01-01, on two samples of the same real phase.

## Result

The new commands were run by hand in an empty repo: a wait is listed, a page written again without a new `--wait` is reported, an answered one leaves the list, and an older stop still counts.

One session wrote page and reply of a saved real phase by these words, in 1.5 minutes: every section in order, no path outside code but the resume line, two lessons saved, nothing due to recall. The page had 622 words before the lessons, where 600 is the limit. It gave the list of waits the phase's lines in place of the branch's; the text now names the branch. That last wording was not run again.

## Watch

The next stops and closes: does a page fit its length, and does a problem stand under a soft head?

## Back-out

Revert the commit. A stop listed by `--wait` then counts as unmarked until it is answered.
